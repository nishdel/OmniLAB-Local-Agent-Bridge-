"""One collector/listener per data directory, shared by browser and native views."""
import json
import os
import threading
import time
import uuid
from .codex_usage import RolloutReader
from .telemetry import LOG, Store
from .process_control import Lock, identity, alive


def atomic_json(path, value):
    temp = path.with_name(path.name + f'.{os.getpid()}.tmp')
    temp.write_text(json.dumps(value), encoding='utf-8')
    for attempt in range(20):
        try:
            os.replace(temp, path)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(.025)


def monitor_status(config):
    try:
        result = json.loads((config.data_dir / 'monitor.json').read_text(encoding='utf-8'))
        result['running'] = alive(result.get('process')) and result.get('stopped_at') is None
        return result
    except (OSError, ValueError, TypeError):
        return {'running':False, 'status':'not started'}


def stop_monitor(config):
    status = monitor_status(config)
    if status.get('running'):
        atomic_json(config.data_dir / 'monitor-stop.json', {'generation':status['generation']})
    return status


class Collector:
    def __init__(self, config, backfill=False):
        self.config = config
        self.store = Store(config.data_dir, max_bytes=config.telemetry_max_bytes)
        self.reader = RolloutReader(config, self.store, backfill)
        self.stop_event = threading.Event()
        self.receiver = self.thread = self.lease = None
        self.state = {}

    def health(self):
        from .monitor import store_key
        return {k:v for k,v in self.state.items() if k not in ('process',)} | {'store_key':store_key(self.config)}

    def start(self, strict=False):
        try:
            self.lease = Lock(self.config.data_dir / 'collector.lock')
            self.lease.__enter__()
        except RuntimeError:
            self.lease = None
            if strict and not monitor_status(self.config).get('url'):
                raise RuntimeError('Collector already running without a browser view; stop its owner before retrying')
            return False
        try:
            from .monitor import MonitorView
            view = MonitorView(self.config)
            if strict and (not self.config.otel_port or not view.roots):
                raise ValueError('Browser monitor requires a nonzero otel_port and approved_projects or source_root')
            self.state = dict(status='running', process=identity(), generation=uuid.uuid4().hex,
                              started_at=time.time(), updated_at=None, last_scan_at=None, error=None,
                              url=f'http://127.0.0.1:{self.config.otel_port}/' if view.roots and self.config.otel_port else None)
            if self.config.otel_port:
                from .otel import make_receiver
                try:
                    self.receiver = make_receiver(self.store, self.config.otel_port,
                                                  view=view if view.roots else None, health=self.health)
                except OSError:
                    if strict:
                        raise RuntimeError(f'Port {self.config.otel_port} is occupied; no alternate listener was started') from None
                    self.state['url'] = None
                    self.state['error'] = 'Telemetry port unavailable; rollout collection only'
                    LOG.warning('otel_receiver_unavailable port=%d', self.config.otel_port)
                if self.receiver:
                    threading.Thread(target=self.receiver.serve_forever, daemon=True).start()
            atomic_json(self.config.data_dir / 'monitor.json', self.state)
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()
            return True
        except Exception:
            if self.receiver:
                self.receiver.shutdown()
                self.receiver.server_close()
            self.lease.__exit__()
            self.lease = None
            raise

    def run(self):
        LOG.info('collector_started metadata_only=true')
        try:
            while not self.stop_event.is_set():
                try:
                    stop = json.loads((self.config.data_dir/'monitor-stop.json').read_text(encoding='utf-8'))
                    if stop.get('generation') == self.state['generation']:
                        self.stop_event.set()
                        break
                except (OSError, ValueError):
                    pass
                try:
                    self.store.ensure_capacity()
                    self.reader.poll()
                    self.state.update(last_scan_at=time.time(), error=None)
                except Exception as error:
                    self.state['error'] = f'Collection incomplete ({type(error).__name__}); check permissions, capacity and runtime logs'
                    LOG.warning('collector_poll_failed type=%s', type(error).__name__)
                self.state['updated_at'] = time.time()
                atomic_json(self.config.data_dir / 'monitor.json', self.state)
                self.stop_event.wait(self.config.poll_seconds)
        finally:
            self.stop_event.set()
            if self.receiver:
                self.receiver.shutdown()
                self.receiver.server_close()
                self.receiver = None
            try:
                self.state.update(status='stopped', stopped_at=time.time())
                atomic_json(self.config.data_dir / 'monitor.json', self.state)
            finally:
                if self.lease:
                    self.lease.__exit__()
                    self.lease = None

    def close(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=10)
