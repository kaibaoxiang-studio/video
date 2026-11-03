"""标准库 JSON Schema 子集校验器，替代 jsonschema，去掉 venv 依赖。

只实现本 Skill schema 用到的关键字：type、required、enum、const、pattern、
minItems、minLength、uniqueItems、additionalProperties、items、properties、
$ref（限 #/$defs/x 形式）。不是通用 draft 实现，只服务 single_point.schema.json。
"""
import re

_TYPES = {
    'object': dict, 'array': list, 'string': str,
    'boolean': bool, 'null': type(None),
}


def _type_ok(value, name):
    if name == 'number':
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == 'integer':
        return isinstance(value, int) and not isinstance(value, bool)
    if name == 'boolean':
        return isinstance(value, bool)
    py = _TYPES[name]
    if py is int:
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, py)


class SchemaError(ValueError):
    pass


def validate(data, schema, defs=None, path='$'):
    if defs is None:
        defs = schema.get('$defs', {})

    ref = schema.get('$ref')
    if ref:
        name = ref.split('/')[-1]
        return validate(data, defs[name], defs, path)

    const = schema.get('const')
    if 'const' in schema and data != const:
        raise SchemaError(f'{path}: 必须为常量 {const!r}')

    enum = schema.get('enum')
    if enum is not None and data not in enum:
        raise SchemaError(f'{path}: 取值须属于 {enum}')

    types = schema.get('type')
    if types is not None:
        names = [types] if isinstance(types, str) else types
        if not any(_type_ok(data, n) for n in names):
            raise SchemaError(f'{path}: 类型须为 {types}')

    if isinstance(data, str):
        pat = schema.get('pattern')
        if pat is not None and re.search(pat, data) is None:
            raise SchemaError(f'{path}: 不匹配 /{pat}/')
        ml = schema.get('minLength')
        if ml is not None and len(data) < ml:
            raise SchemaError(f'{path}: 长度须 ≥ {ml}')

    if isinstance(data, list):
        mi = schema.get('minItems')
        if mi is not None and len(data) < mi:
            raise SchemaError(f'{path}: 元素数须 ≥ {mi}')
        if schema.get('uniqueItems'):
            seen = []
            for v in data:
                if v in seen:
                    raise SchemaError(f'{path}: 元素须唯一')
                seen.append(v)
        item_schema = schema.get('items')
        if item_schema is not None:
            for i, v in enumerate(data):
                validate(v, item_schema, defs, f'{path}[{i}]')

    if isinstance(data, dict):
        for key in schema.get('required', []):
            if key not in data:
                raise SchemaError(f'{path}: 缺少必填字段 {key}')
        props = schema.get('properties', {})
        addl = schema.get('additionalProperties', True)
        for key, v in data.items():
            if key in props:
                validate(v, props[key], defs, f'{path}.{key}')
            elif addl is False:
                raise SchemaError(f'{path}: 不允许额外字段 {key}')
            elif isinstance(addl, dict):
                validate(v, addl, defs, f'{path}.{key}')


def check_schema(schema):
    """占位：本子集不自校验 meta-schema，保留调用点兼容。"""
    return True
