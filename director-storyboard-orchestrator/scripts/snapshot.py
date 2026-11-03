"""跨 Python/Node 一致的 JSON 快照 hash，供单点模式校验原稿基线。不是签名。"""
import hashlib
import json
import math
from decimal import Decimal


def snapshot_hash(value):
    # ECMAScript's shortest-decimal representation, including its fixed/exponent
    # thresholds. Do not turn an integral float into int: that loses its shortest
    # decimal representation (e.g. 1.0000000000000001e18).
    def number(node):
        if not math.isfinite(node):
            raise ValueError('JSON 数值必须有限')
        if node == math.trunc(node) and abs(node) > 2**53 - 1:
            raise ValueError('JSON 整数超出跨语言精确范围；请用字符串保存标识或高精度数据')
        if node == 0:
            return '0'
        token = repr(node).lower()
        if 1e-6 <= abs(node) < 1e21:
            return format(Decimal(token), 'f').rstrip('0').rstrip('.') if '.' in format(Decimal(token), 'f') else format(Decimal(token), 'f')
        mantissa, exponent = token.split('e')
        return mantissa.removesuffix('.0') + 'e' + ('+' if int(exponent) >= 0 else '-') + str(abs(int(exponent)))
    def canonical(node):
        if node is None: return 'null'
        if isinstance(node, bool): return 'true' if node else 'false'
        if isinstance(node, (int, float)): return number(node)
        if isinstance(node, str):
            require(not any(0xD800 <= ord(c) <= 0xDFFF for c in node), 'JSON 字符串含孤立 surrogate；请使用有效 Unicode')
            return json.dumps(node, ensure_ascii=False)
        if isinstance(node, dict):
            require(all(isinstance(k, str) for k in node), 'JSON 对象 key 必须为字符串')
            require(not any(0xD800 <= ord(c) <= 0xDFFF for k in node for c in k), 'JSON key 含孤立 surrogate；请使用有效 Unicode')
            # JS sorts UTF-16 code units, not Unicode code points.
            keys = sorted(node, key=lambda k: k.encode('utf-16-be'))
            # JSON.stringify enumerates integer property keys before other keys.
            indexes = [k for k in keys if k.isascii() and k.isdecimal() and str(int(k)) == k and int(k) < 2**32-1]
            keys = sorted(indexes, key=int) + [k for k in keys if k not in indexes]
            return '{' + ','.join(canonical(k)+':'+canonical(node[k]) for k in keys) + '}'
        if isinstance(node, list):
            return '[' + ','.join(canonical(v) for v in node) + ']'
        raise ValueError('hash 输入必须为 JSON 数据')
    raw = canonical(value)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)
