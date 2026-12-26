"""Native generation validation. No SDK operation runs until the full batch passes."""
import json
import re
import time
from .task_contract import safe_path


class GenerationError(ValueError):
    termination_confirmed = True

    def __init__(self, kind):
        self.kind = kind
        super().__init__('Rejected complete provider response: '+kind+'; no tool dispatched')


def malformed_500(status, raw):
    if status != 500 or len(raw) >= 4096:
        return False
    try:
        body = strict_loads(raw)
    except ValueError:
        return False
    return (isinstance(body, dict) and set(body)=={'error'} and isinstance(body['error'],str)
            and bool(re.fullmatch(r'llama-server returned invalid tool call arguments for '
                                  r'"(?:file_editor|terminal|think|finish)": unexpected end of JSON input',body['error'])))


def strict_loads(raw):
    def pairs(values):
        result = dict(values)
        if len(result) != len(values):
            raise GenerationError('duplicate_argument_key')
        return result
    def invalid(_):
        raise GenerationError('invalid_numeric_argument')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def schemas(tools):
    from jsonschema import Draft202012Validator
    def local(value):
        if isinstance(value,dict):
            if any(k.startswith('$') for k in value):
                raise ValueError('Remote or indirect schema not allowed')
            for v in value.values():
                local(v)
        if isinstance(value,list):
            for v in value:
                local(v)
    validators={}
    for tool in tools:
        fn=tool['function']
        name=fn['name']
        schema=fn['parameters']
        local(schema)
        if (name in validators or tool.get('type')!='function' or schema.get('type')!='object'
                or not isinstance(schema.get('properties'),dict)
                or name not in ('terminal','file_editor','think','finish')):
            raise ValueError('Unqualified tool schema')
        Draft202012Validator.check_schema(schema)
        validators[name]=Draft202012Validator(schema | {'additionalProperties':False})
    return validators


def validate(calls, validators, contract):
    seen=set()
    for call in calls:
        fn=call['function']
        name=fn['name']
        try:
            args=strict_loads(fn['arguments'])
            json.dumps(args,ensure_ascii=False,allow_nan=False).encode('utf-8')
        except GenerationError:
            raise
        except (ValueError,TypeError):
            raise GenerationError('malformed_arguments') from None
        if not isinstance(name,str) or name not in validators or not validators[name].is_valid(args):
            raise GenerationError('invalid_tool_schema')
        key=(name,json.dumps(args,sort_keys=True,allow_nan=False))
        if key in seen:
            raise GenerationError('duplicate_tool_call')
        seen.add(key)
        if name!='file_editor':
            continue
        op,path=args.get('command'),args.get('path')
        if not isinstance(op,str) or not isinstance(path,str):
            raise GenerationError('missing_editor_fields')
        if op=='view' and path in ('/workspace','/workspace/','.'):
            continue
        try:
            relative=safe_path(path.removeprefix('/workspace/'))
        except ValueError:
            raise GenerationError('unsafe_editor_path') from None
        allowed=set(contract.permitted_files)
        if op=='view':
            allowed.update(contract.context_files+contract.acceptance_files)
        if relative not in allowed:
            raise GenerationError('out_of_scope_editor_path')
        fields={'insert':('insert_line','new_str'),'str_replace':('old_str','new_str'),
                'create':('file_text',),'view':()}
        if op not in fields or any(k not in args for k in fields[op]):
            raise GenerationError('missing_editor_fields')
        if op=='insert' and (type(args['insert_line']) is not int or args['insert_line']<0):
            raise GenerationError('invalid_insert_line')
        if op=='str_replace' and not args['old_str']:
            raise GenerationError('empty_replacement_target')
        if sum(x['function']['name']=='file_editor' for x in calls)>1 and op!='view':
            raise GenerationError('submit_one_edit_at_a_time')


async def generate(provider, contract, body, remaining, repairs, log):
    """Retry only confirmed no-execution failures. Reuse original SDK state, never partial JSON."""
    tools=body['tools']
    validators=schemas(tools)
    messages=body['messages']
    limits=contract.limits
    for index in range(remaining):
        start=time.time()
        try:
            result=await provider.chat(contract.model,messages,limits,tools=tools)
            validate(result['tool_calls'],validators,contract)
        except GenerationError as exc:
            retry=index < repairs and index+1<remaining
            log(dict(kind=exc.kind,number=index+1,started=start,seconds=time.time()-start,
                     retry=retry,usage=provider.last_usage,accounting=provider.last_accounting))
            if not retry:
                raise GenerationError(exc.kind+'; recovery budget exhausted, split the edit') from exc
            messages=body['messages']+[dict(role='user',content=(
                'Controller: the last tool call was rejected before execution ('+exc.kind+'). '
                'No change was applied. Regenerate one smaller complete call. Use only declared files. '
                'For large edits insert a short section at a time, then continue with the next section. '
                'Use the exact tool schema. Do not repeat prior successful operations.'))]
            continue
        return result
    raise ValueError('SDK inference step budget exhausted')
