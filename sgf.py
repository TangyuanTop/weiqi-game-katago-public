# -*- coding: utf-8 -*-
"""sgf.py —— SGF 棋谱的导出与读取（棋盘与主变化子集）

SGF 坐标：左上角为 aa，横坐标在前、纵坐标在后，字母 a~z 表示 1~26。
例：9 路棋盘 D4 -> dd。

读取器支持 B/W 主变化和旧式 tt 过手；不静默拼接分支。初始摆子、
让子、变化分支等无法安全重放为单一对局的情况会明确拒绝。
"""

from goboard import BLACK, WHITE


class SGFError(ValueError):
    """SGF 无法安全还原成单一主变化。"""


def _coord(i):
    return chr(ord("a") + i - 1)


def _escape(value):
    return str(value).replace("\\", "\\\\").replace("]", "\\]")


def _decode_props(text):
    """解析 SGF 属性，并跳过 [] 内的转义字符。"""
    props = []
    i = 0
    n = len(text)
    while i < n:
        while i < n and (text[i].isspace() or text[i] == ";"):
            i += 1
        if i >= n or not text[i].isalpha():
            break
        start = i
        while i < n and text[i].isalpha():
            i += 1
        key = text[start:i]
        values = []
        while True:
            while i < n and (text[i].isspace() or text[i] == ";"):
                i += 1
            if i >= n or text[i] != "[":
                break
            i += 1
            value = []
            escaped = False
            while i < n:
                ch = text[i]
                i += 1
                if escaped:
                    value.append(ch)
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == "]":
                    break
                else:
                    value.append(ch)
            values.append("".join(value))
        props.append((key, values))
    return props


def _main_nodes(text):
    """返回主变化中的节点属性；遇到分支直接报错。"""
    stripped = text.lstrip()
    if not stripped.startswith("("):
        raise SGFError("不是有效的 SGF 文本")

    start = text.find(";")
    if start < 0:
        raise SGFError("SGF 中没有棋局节点")
    depth = 0
    in_value = False
    escaped = False
    nodes = []
    node_start = None

    for i, ch in enumerate(text):
        if in_value:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == "]":
                in_value = False
            continue
        if ch == "[":
            in_value = True
        elif ch == "(":
            depth += 1
            if depth > 1:
                raise SGFError("暂不支持带变化分支的 SGF，请先在棋谱编辑器里导出主变化")
        elif ch == ")":
            depth -= 1
            if node_start is not None:
                nodes.append(text[node_start:i])
                node_start = None
            if depth == 0:
                break
        elif ch == ";" and depth == 1:
            if node_start is not None:
                nodes.append(text[node_start:i])
            node_start = i + 1
    if depth != 0:
        raise SGFError("SGF 括号不完整")
    return nodes


def to_sgf(board, black_name="Black", white_name="White", result=""):
    """把当前棋盘的历史着法导出为 SGF 文本。"""
    head = ["(;GM[1]FF[4]CA[UTF-8]AP[GoAI:1.0]",
            "SZ[%d]KM[%g]PB[%s]PW[%s]RE[%s]"
            % (board.size, board.komi, _escape(black_name),
               _escape(white_name), _escape(result))]
    body = []
    for rec in board.history:
        color = "B" if rec["color"] == BLACK else "W"
        if rec["pos"] == -1:
            body.append(";%s[]" % color)
        else:
            x, y = board.xy(rec["pos"])
            body.append(";%s[%s%s]" % (color, _coord(x), _coord(y)))
    return "".join(head) + "\n" + "".join(body) + ")\n"


def parse_sgf(text):
    """解析单一主变化，返回 (尺寸, 贴目, 初始黑子, 初始白子, 着法)。

    着法元素为 (color, x, y)；过手为 (color, None, None)。
    """
    nodes = _main_nodes(text)
    if not nodes:
        raise SGFError("SGF 中没有棋局节点")

    root = dict()
    for key, values in _decode_props(nodes[0]):
        root[key.upper()] = values

    try:
        size = int(root.get("SZ", ["19"])[0])
    except (TypeError, ValueError):
        raise SGFError("SGF 的棋盘尺寸无效")
    if not 5 <= size <= 25:
        raise SGFError("暂不支持 %d 路棋盘（支持 5~25 路）" % size)

    try:
        komi = float(root.get("KM", ["7.5"])[0])
    except (TypeError, ValueError):
        raise SGFError("SGF 的贴目无效")

    if root.get("AB") or root.get("AW") or root.get("HA"):
        raise SGFError("暂不支持含初始摆子或让子的 SGF；请导出普通对局主变化")

    moves = []
    expected = BLACK
    for node in nodes[1:]:
        props = _decode_props(node)
        for key, values in props:
            key = key.upper()
            if key not in ("B", "W", "C", "N", "BL", "WL", "OB", "OW"):
                raise SGFError("暂不支持 SGF 属性 %s；请导出主变化" % key)
        move_props = [(key, values) for key, values in props
                      if key.upper() in ("B", "W")]
        if len(move_props) > 1:
            raise SGFError("同一 SGF 节点里出现多个着法")
        if not move_props:
            continue
        key, values = move_props[0]
        color = BLACK if key.upper() == "B" else WHITE
        if color != expected:
            raise SGFError("SGF 着法顺序错误：第 %d 手应为%s" %
                           (len(moves) + 1, "黑" if expected == BLACK else "白"))
        if len(values) != 1:
            raise SGFError("SGF 的 %s 属性必须且只能有一个坐标" % key)
        raw = values[0].strip()
        if raw == "":
            moves.append((color, None, None))
        elif raw.lower() == "tt" and size <= 19:
            moves.append((color, None, None))       # 旧 SGF 的过手写法
        else:
            x, y = _sgf_point(raw, size, key)
            moves.append((color, x, y))
        expected = WHITE if expected == BLACK else BLACK
    return size, komi, [], [], moves


def _sgf_point(raw, size, prop):
    if len(raw) != 2:
        raise SGFError("SGF 的 %s 坐标“%s”无效" % (prop, raw))
    x = ord(raw[0].lower()) - ord("a") + 1
    y = ord(raw[1].lower()) - ord("a") + 1
    if not (1 <= x <= size and 1 <= y <= size):
        raise SGFError("SGF 的 %s 坐标“%s”超出 %d 路棋盘" %
                       (prop, raw, size))
    return x, y
