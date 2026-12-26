FROM ghcr.io/open-webui/open-webui@sha256:a537bbe1e6b428820f52ed4a029d7fff97062e24d5cf32c365fba36fd0542def
COPY opencode /usr/local/bin/opencode
RUN chmod 755 /usr/local/bin/opencode && mkdir -p /home/worker/.local/share/opencode && chown -R 10001:10001 /home/worker
ENTRYPOINT ["/usr/local/bin/opencode"]
