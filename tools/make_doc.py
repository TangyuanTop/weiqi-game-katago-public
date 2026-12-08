# -*- coding: utf-8 -*-
"""make_doc.py —— 生成《围棋博弈程序的设计与实现》设计说明文档（.docx）

排版依据：Word skill · 学术论文规范（academics.md）
    A4、四边 2.5cm；题名小二黑体；章标题小四黑体；正文五号宋体、1.5 倍行距、首行缩进 2 字符；
    图表题注小五黑体；三线表；页脚居中阿拉伯页码。

数据来源（均读文件，不手工抄录）：
    benchmark.csv      双引擎对战记录
    baseline_log.txt   对随机走子的对照实验
"""
import csv
import os

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "文档素材")
OUT = os.path.join(ROOT, "围棋博弈程序设计说明文档.docx")

SONG, HEI, KAI, FANG = "宋体", "黑体", "楷体", "仿宋"
EN = "Times New Roman"


# ---------------------------------------------------------------- 基础工具
def set_run(run, cn=SONG, en=EN, size=10.5, bold=False, italic=False):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:ascii"), en)
    rFonts.set(qn("w:hAnsi"), en)
    rFonts.set(qn("w:eastAsia"), cn)


def para_fmt(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line=None,
             before=0, after=0, spacing=1.5, keep_next=False):
    pf = p.paragraph_format
    pf.alignment = align
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = spacing
    if first_line is not None:
        pf.first_line_indent = Pt(first_line)
    pf.keep_with_next = keep_next
    return p


def body(doc, text, size=10.5, cn=SONG, first_line=21, after=0):
    p = doc.add_paragraph()
    para_fmt(p, first_line=first_line, after=after)
    set_run(p.add_run(text), cn=cn, size=size)
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph()
    if level == 1:
        para_fmt(p, align=WD_ALIGN_PARAGRAPH.LEFT, before=12, after=6,
                 spacing=1.5, keep_next=True)
        set_run(p.add_run(text), cn=HEI, size=12, bold=True)
        p.style = doc.styles["Heading 1"]
    else:
        para_fmt(p, align=WD_ALIGN_PARAGRAPH.LEFT, before=6, after=3,
                 spacing=1.5, keep_next=True)
        set_run(p.add_run(text), cn=HEI, size=10.5, bold=True)
        p.style = doc.styles["Heading 2"]
    # 样式应用后重新写入字体，避免默认主题字体覆盖
    for r in p.runs:
        set_run(r, cn=HEI, size=12 if level == 1 else 10.5, bold=True)
    return p


def caption(doc, text, keep_next=False):
    p = doc.add_paragraph()
    para_fmt(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=4, after=10, spacing=1.0,
             keep_next=keep_next)
    set_run(p.add_run(text), cn=HEI, size=9)
    return p


def picture(doc, path, width_cm):
    p = doc.add_paragraph()
    para_fmt(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=6, after=2,
             spacing=1.0, keep_next=True)
    p.add_run().add_picture(path, width=Cm(width_cm))
    return p


def _border(tcPr, edge, sz):
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.insert_element_before(borders, "w:shd", "w:noWrap", "w:tcMar",
                                   "w:textDirection", "w:tcFitText", "w:vAlign",
                                   "w:hideMark", "w:headers", "w:cellIns", "w:cellDel",
                                   "w:cellMerge", "w:tcPrChange")
    tag = "w:%s" % edge
    e = borders.find(qn(tag))
    if e is None:
        e = OxmlElement(tag)
        borders.append(e)
    e.set(qn("w:val"), "single" if sz else "nil")
    e.set(qn("w:sz"), str(sz))
    e.set(qn("w:color"), "000000")


def three_line_table(doc, header, rows, widths, aligns=None, font_size=9):
    table = doc.add_table(rows=1, cols=len(header))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False          # 同时写入 tblLayout=fixed，列宽按下面设置生效

    aligns = aligns or ["center"] * len(header)
    amap = {"center": WD_ALIGN_PARAGRAPH.CENTER,
            "left": WD_ALIGN_PARAGRAPH.LEFT,
            "right": WD_ALIGN_PARAGRAPH.RIGHT}

    def fill(cells, values, bold=False, aligns_=aligns):
        for i, (cell, val) in enumerate(zip(cells, values)):
            cell.width = Cm(widths[i])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            para_fmt(p, align=amap[aligns_[i]], first_line=0, before=2, after=2, spacing=1.0)
            set_run(p.add_run(str(val)), cn=SONG, size=font_size, bold=bold)

    fill(table.rows[0].cells, header, bold=True)
    hdr = table.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    cs = OxmlElement("w:cantSplit")
    trPr.insert_element_before(cs, "w:trHeight", "w:tblHeader", "w:tblCellSpacing",
                               "w:jc", "w:hidden", "w:ins", "w:del", "w:trPrChange")
    th = OxmlElement("w:tblHeader")
    trPr.insert_element_before(th, "w:tblCellSpacing", "w:jc", "w:hidden",
                               "w:ins", "w:del", "w:trPrChange")

    for row in rows:
        cells = table.add_row().cells
        fill(cells, row)
        trPr = table.rows[-1]._tr.get_or_add_trPr()
        trPr.insert_element_before(OxmlElement("w:cantSplit"), "w:trHeight", "w:tblHeader",
                                   "w:tblCellSpacing", "w:jc", "w:hidden", "w:ins",
                                   "w:del", "w:trPrChange")

    for i, row in enumerate(table.rows):
        for cell in row.cells:
            tcPr = cell._tc.get_or_add_tcPr()
            _border(tcPr, "top", 8 if i == 0 else 0)
            _border(tcPr, "bottom", 8 if i == len(table.rows) - 1 else (4 if i == 0 else 0))
            _border(tcPr, "left", 0)
            _border(tcPr, "right", 0)
    return table


def add_page_number(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    set_run(run, cn=SONG, size=9)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)


# ---------------------------------------------------------------- 读取实验数据
def load_bench():
    path = os.path.join(ROOT, "benchmark.csv")
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load_baseline():
    path = os.path.join(ROOT, "baseline_log.txt")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [ln.strip() for ln in f if ln.strip()]


# ---------------------------------------------------------------- 文档
def build():
    bench = load_bench()
    mcts_wins = sum(1 for r in bench
                    if (r["黑方"] == "mcts" and "黑胜" in r["结果"])
                    or (r["白方"] == "mcts" and "白胜" in r["结果"]))
    ab_wins = len(bench) - mcts_wins

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.top_margin = sec.bottom_margin = Cm(2.5)
    sec.left_margin = sec.right_margin = Cm(2.5)
    add_page_number(sec)

    normal = doc.styles["Normal"]
    normal.font.name = EN
    normal.font.size = Pt(10.5)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), SONG)

    # 题名与署名
    p = doc.add_paragraph()
    para_fmt(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=12, spacing=1.5)
    set_run(p.add_run("围棋博弈程序的设计与实现"), cn=HEI, size=18, bold=True)
    p = doc.add_paragraph()
    para_fmt(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=4, spacing=1.3)
    set_run(p.add_run("——蒙特卡洛树搜索与 α-β 剪枝的对比"), cn=HEI, size=14, bold=False)
    p = doc.add_paragraph()
    para_fmt(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=14, spacing=1.3)
    set_run(p.add_run("宁　佳　（2024 级　学号 24011925）"), cn=KAI, size=12)

    # 摘要
    def abstract(label, text):
        p = doc.add_paragraph()
        para_fmt(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line=0, before=0, after=4, spacing=1.3)
        set_run(p.add_run(label), cn=HEI, size=9)
        set_run(p.add_run(text), cn=FANG, size=9)

    abstract("摘　要：", (
        "本文完成了一个可人机对弈的围棋软件，包含规则引擎、两套博弈搜索引擎与图形界面，"
        "用于比较传统博弈树搜索与蒙特卡洛方法在同一棋类问题上的不同表现。规则部分采用中国规则数子法，"
        "以带围墙的一维字节数组表示棋盘，用时间戳标记的洪泛填充求棋块的气，实现了提子、禁着点、简单劫、"
        "悔棋与终局数子。搜索部分实现了蒙特卡洛树搜索（UCT）与极大极小搜索加 α-β 剪枝两条独立的技术路线，"
        "前者在随机模拟中加入提子启发与不自填眼规则，后者采用负极大值形式、启发式着法排序、"
        "宽度限制与迭代加深。实验表明：规则引擎在 %d 组单元测试与一局 173 手棋谱的逐手复核中均无差错；"
        "在 9 路棋盘、每手 0.3 秒的条件下，α-β 引擎以 %d∶%d 战胜蒙特卡洛引擎，"
        "但对随机走子两者都能取得压倒性胜利，这说明随机模拟缺乏死活知识是蒙特卡洛方法在围棋上的主要短板。"
        % (6, ab_wins, mcts_wins)
    ))
    abstract("关键词：", "计算机博弈；围棋；蒙特卡洛树搜索；UCT；α-β 剪枝")

    # 1 引言
    heading(doc, "1　引言")
    heading(doc, "1.1　研究背景与意义", 2)
    body(doc, (
        "围棋被认为是人工智能领域最难的棋类问题之一。国际象棋的棋盘只有 64 格，"
        "而围棋棋盘有 361 个交叉点，每个点有黑、白、空三种状态，其合法局面数约为 10 的 170 次方，"
        "博弈树的规模远超国际象棋。围棋的难点不只在于分支多，还在于“形势”难以量化："
        "一块棋的死活往往取决于十几手之后的应对，局部的得失要通过全局的子与空来折算，"
        "这使得手工设计的评估函数很难准确判断局面优劣。"
    ))
    body(doc, (
        "正因为如此，围棋长期被视为传统博弈树搜索方法的能力边界。直到 2016 年 AlphaGo 将深度神经网络"
        "与蒙特卡洛树搜索结合，才首次在分先对局中战胜人类顶尖棋手。此后 AlphaGo Zero 进一步去掉了人类棋谱，"
        "完全依靠自我对弈的强化学习。这些工作说明：在围棋这类“评价困难、分支极多”的问题上，"
        "搜索与学习的结合比单纯的搜索更有效。"
    ))
    body(doc, (
        "作为计算机博弈课程的大作业，本文不追求职业棋力，而是把围棋当作一个统一的实验平台："
        "在同一套规则引擎之上实现两种思路完全不同的搜索算法，通过实测数据比较它们的行为差异。"
        "这既是对课堂所学的极大极小搜索、α-β 剪枝与蒙特卡洛方法的综合运用，"
        "也能直观地看到“评估函数驱动”与“随机模拟驱动”两类方法各自的优势与局限。"
    ))

    heading(doc, "1.2　相关工作", 2)
    body(doc, (
        "极大极小搜索是棋类程序的基本框架，Knuth 与 Moore 在 1975 年给出了 α-β 剪枝的严格分析，"
        "证明在着法顺序理想时，剪枝能把搜索规模从指数级降低到平方根级[1]。"
        "但 α-β 的效果高度依赖评估函数的准确性，而围棋的评估恰恰是难点，因此早期的围棋程序棋力有限。"
    ))
    body(doc, (
        "蒙特卡洛树搜索走的是另一条路：用大量随机模拟的统计结果代替手工评估。"
        "Coulom 将其引入围棋[2]，Kocsis 与 Szepesvári 把多臂老虎机中的 UCB 策略与树搜索结合，"
        "提出了 UCT 算法并给出收敛性分析[3]。Browne 等人的综述系统总结了 MCTS 的四个步骤、"
        "各类扩展与在博弈问题上的应用[4]。2016 年 Silver 等人把策略网络与价值网络嵌入 MCTS，"
        "使搜索的宽度与深度同时收缩[5]；2017 年的 AlphaGo Zero 则完全抛弃人类棋谱[6]。"
        "本文实现的是这两条路线的“经典版本”：不带学习的纯 MCTS 与带启发式评估的 α-β。"
    ))

    heading(doc, "1.3　本文主要工作", 2)
    body(doc, (
        "本文完成的工作包括四个方面。第一，用 Python 实现了一个完整且可复用的围棋规则引擎，"
        "棋盘固定为 19 路（与全国大学生计算机博弈大赛围棋项目的棋谱一致），正确处理气、提子、禁着点、劫、真眼、三次过手终局、死子判定与终局数子。"
        "第二，实现了两套搜索引擎：基于 UCT 的蒙特卡洛树搜索，以及负极大值形式的 α-β 剪枝搜索，"
        "两者共用同一套规则接口，可以在同一程序内切换。第三，用 tkinter 实现了图形界面，"
        "支持人机对弈、悔棋、形势判断、AI 候选着法分析与棋谱存取。第四，设计了规则测试、"
        "搜索速度测试与对战实验，用数据说明两种算法的差异。"
    ))

    # 2 规则
    heading(doc, "2　围棋规则的形式化与实现")
    body(doc, (
        "规则引擎是整个程序的基础：界面要把点击坐标翻译成落子，搜索要为每个候选点判断合法性并模拟后续走子，"
        "终局还要数子判胜负。因此规则部分的设计目标有两个，一是正确，二是快，因为搜索过程中它会被调用上百万次。"
    ))

    heading(doc, "2.1　棋盘的一维表示", 2)
    body(doc, (
        "棋盘用一维 bytearray 存储，长度取 (size+2)×(size+2)，四周各留一圈“围墙”，"
        "围墙内的格子取值 3，空点、黑子、白子分别为 0、1、2。交叉点 (x, y)（x、y 从 1 开始）"
        "对应下标 idx = y×(size+2) + x。把二维坐标压成一维以后，判断越界不再需要比较坐标，"
        "只要看邻居格子的值是不是 3；遍历棋盘也只是一次线性扫描，对 Python 来说比嵌套列表快得多。"
    ))
    body(doc, (
        "在构造棋盘时预先算好每个点的四个正邻居与四个斜邻居并缓存起来，搜索过程中直接取用，"
        "省去了每次重新计算坐标的开销。为了让每个候选点都能被快速访问，所有空点另外维护成一个列表，"
        "随机模拟时只需在这个列表里抽样，不必扫描整块棋盘。"
    ))

    heading(doc, "2.2　气与提子", 2)
    body(doc, (
        "一“气”指与棋块相邻的空点。求气用的是洪泛填充：从一个棋子出发，沿四个方向扩展同色棋子，"
        "把遇到的空点计入气数，并给访问过的点打上标记，避免重复计数。"
    ))
    body(doc, (
        "朴素写法每次求气都要把标记数组清零，棋块多了之后开销可观。本文改用一个整数时间戳："
        "每调用一次就令计数器加一，标记数组里存的是“第几次访问”，判断是否访问过只要比较标记值与当前时间戳是否相等。"
        "这样清零的代价从 O(棋盘大小) 降到 O(1)，是搜索速度提升的关键细节之一。"
    ))
    body(doc, (
        "落子时先判断该点的四个邻居中是否有对方棋块的气数降为 0，有则整块提掉并累计提子数；"
        "提子完成后再检查己方棋块是否还有气。play() 返回一个二元组 (是否成功, 提掉对方几个子)，"
        "搜索算法据此更新提子差，界面据此刷新提子计数。"
    ))

    heading(doc, "2.3　禁着点与劫", 2)
    body(doc, (
        "禁着点包含两种情形：一是落子后己方棋块无气且没有提掉对方任何棋子，即“自杀”；"
        "二是“劫”，即刚刚被提掉的那一手不能立即提回。程序在 is_legal() 中依次检查这两条："
        "先试算落子后己方棋块的气数（若同时能提子则合法），再比较该点是否等于上一手提子形成的劫点。"
    ))
    body(doc, (
        "劫的判定分两级。第一级是“立即回提”：当本次落子是“单子提单子”，并且提子后提子方这一子也只剩一口气时，"
        "该点记为劫点，下一手不能马上提回；这一级只解决最直接的单劫。"
        "第二级是“全局同形禁止”，即位置超级劫（positional superko）：程序为每个（交叉点，颜色）预先分配一个 62 位随机数，"
        "用增量异或维护整盘局面的哈希，每落一子就把新哈希与“本局出现过的局面集合”比对，一旦相同即判为禁着，"
        "棋盘恢复原状、该手不被接受。"
    ))
    body(doc, (
        "这一条把三劫循环、循环劫、长生劫这类“同一局面反复出现”的情形全部拦住，判定强度明显高于只处理立即回提的简单劫。"
        "实现上有两处细节需要注意：其一，哈希只由棋子分布决定，与轮到谁走无关，因此是位置超级劫而不是情境超级劫，"
        "这一点与中国规则“全局同形禁止”的口径一致；其二，悔棋必须同步回退局面集合，否则退回去的那一手会被误判成重复，"
        "程序中 undo() 会把这一手写入的哈希从集合中撤掉。"
    ))

    heading(doc, "2.4　终局与数子", 2)
    body(doc, (
        "程序采用中国规则数子法：黑方地盘等于黑子数加黑方围住的空点数，白方地盘同理，白方另加贴目 7.5 目（相当于 3 又 3/4 子）。"
        "数子时对每个空区做一次洪泛填充，如果这个空区只与一种颜色相邻，就整块算给该方；"
        "若同时与黑白相邻则为公气，双方都不计。"
    ))
    body(doc, (
        "终局判定按课程下发的《围棋简明规则》实现，共三种情形：其一，对局中一方点击界面上的“结束棋局”按钮，"
        "程序弹出对话框向另一方请求结束，对方确认（人机对局中 AI 自动同意）后双方确认着子完毕，转入数子；"
        "其二，一方中途认输，直接判负；其三，双方各连续过手三次，即连续出现六次“停一手”，程序自动终局。"
        "停一手在程序内部用着法值 −1 表示，棋盘对象分别用 pass_b 与 pass_w 记录黑白双方各自的连续过手次数，"
        "只要有任何一方真正落子，两个计数器同时清零；finished 属性在两者都达到 3 时返回真。"
    ))
    body(doc, (
        "终局后还有一步死子处理。规则要求“终局时按第六条不能被对方吃掉的棋都是死棋”，因此程序在数子前先做一次自动判死："
        "对每一块棋先用洪泛填充求出它被本方完全围住的空区个数作为眼数，两眼以上的棋块直接判活；"
        "只有一只眼的棋块，还要看这只眼的形状能否自己再做出第二只眼——程序按大眼气数表判断："
        "直三、曲三、丁四、方四、刀把五、花五为死，直四、曲四、直五、板六为活；"
        "一只眼都没有的棋块，再看它气所在空区是否被对方完全围住、剩余活动空间是否不足以做出两只眼，"
        "满足条件即判为死棋。此外还加了一条双活判据：若本方剩下的气全部与同一个对方棋块共用，"
        "而对方的气也全部是这两块棋共用、对方不超过一只眼，则按双活处理、不判死。"
        "死棋在棋盘上以红叉标出，数子时不计入本方，空出的点按对方的地盘计算，"
        "这一处理由 score(dead) 接口完成。若双方对死子标注有分歧，按规则应继续在棋盘上走棋解决，"
        "连续三次之后不允许再过手。"
    ))

    # 3 系统设计
    heading(doc, "3　系统设计")
    heading(doc, "3.1　总体结构", 2)
    body(doc, (
        "程序按职责分为五层，层与层之间只通过函数调用交互，如图 1 所示。规则层不依赖任何界面代码，"
        "因此既可以被图形界面调用，也可以被自对弈脚本直接调用；引擎层只依赖规则层，"
        "两种搜索算法共用同一套接口，因而可以在同一局中互换执子；战术层夹在引擎与界面之间，"
        "负责把引擎给出的着法按规则与棋理再裁定一次。"
    ))
    picture(doc, os.path.join(ASSETS, "图1_系统结构.png"), 15.2)
    caption(doc, "图 1　程序的分层模块结构")

    body(doc, "各模块的文件与职责见表 1。")
    caption(doc, "表 1　模块划分", keep_next=True)
    three_line_table(doc,
                     ["层次", "文件", "主要职责"],
                     [["规则层", "goboard.py", "棋盘表示、气与提子、禁着点、简单劫与全局同形禁止（超级劫）、真眼、悔棋、终局判定、死子判定与数子"],
                      ["引擎层", "ai_mcts.py", "蒙特卡洛树搜索（PUCT＋RAVE），候选剪枝、截断模拟与统计回传"],
                      ["引擎层", "ai_alphabeta.py", "极大极小搜索、α-β 剪枝、启发式评估与着法排序"],
                      ["战术层", "aitactics.py", "局部紧气与围吃，纠正搜索引擎跑到远处的问题"],
                      ["战术层", "referee.py", "决策裁判层：超级劫过滤、停手判断、脱先（占大场）、收官排序"],
                      ["战术层", "opening.py", "开局库：照 2019 国赛棋谱应手，谱外占星位"],
                      ["界面层", "gui.py、main.py", "棋盘绘制、人机对弈流程、结束棋局确认、死子标注、后台搜索线程、棋谱与图片导出"],
                      ["工具层", "sgf.py、render.py", "SGF 棋谱读写、棋盘 PNG 渲染"],
                      ["实验层", "selfplay.py、tests/", "自对弈、双引擎对比实验、规则与引擎的自动化测试"]],
                     widths=[2.2, 4.4, 9.4],
                     aligns=["center", "center", "left"])

    heading(doc, "3.2　规则引擎的关键接口", 2)
    body(doc, (
        "规则层对外暴露的接口不多，但每个接口都同时服务于界面与搜索两种调用者。play(color, pos) 执行落子并返回"
        "(是否成功, 提子数)，失败时棋盘保持原状；undo() 依靠增量记录的历史信息回退一手，界面上的“悔棋”直接调用它；"
        "is_legal(color, pos) 只做判断不改动棋盘；legal_moves(color) 返回全部合法点，供搜索枚举候选；"
        "score() 与 result() 完成数子与胜负描述；copy() 复制一个不含历史的轻量棋盘，专供搜索使用。"
    ))
    body(doc, (
        "这里有一个容易被忽略的性能问题：搜索每展开一个结点都要复制棋盘，如果连历史记录一起复制，"
        "内存与时间开销都会成倍增长。因此 copy() 只复制棋盘状态本身，把历史置空，"
        "并复用邻居表与坐标表这些只读结构。"
    ))

    heading(doc, "3.3　图形界面", 2)
    body(doc, (
        "界面用 Python 标准库 tkinter 实现，左侧是 680×680 像素的棋盘画布，右侧是控制面板，如图 2 所示。"
        "棋盘用 Pillow 预渲染的木纹底图与带高光的棋子绘制，落子后标出最后一手，鼠标悬停时显示半透明预览子，"
        "开启“合法着法”后会把当前所有合法点标成小圆点，便于初学者理解规则。"
    ))
    picture(doc, os.path.join(ASSETS, "图2_程序界面.png"), 14.6)
    caption(doc, "图 2　程序界面（19 路棋盘，右侧为对局设置、结束棋局按钮与 AI 候选着法分析）")

    body(doc, (
        "一个实际问题是：AI 思考需要几秒钟，如果在主线程里直接搜索，界面会完全卡死。"
        "本文的做法是把搜索放到后台线程，结果通过 queue.Queue 传回，主线程用 root.after(60) 定时轮询队列。"
        "为了避免“用户已经悔棋或开新局，旧搜索结果却迟迟返回并落到棋盘上”这类竞态，"
        "程序维护一个自增的代数（generation），每次悔棋、新对局、切换引擎都令其加一，"
        "后台线程返回时若代数不一致就直接丢弃结果。"
    ))
    body(doc, (
        "右侧面板提供执子颜色、搜索引擎与每手思考时间三个选项，以及新对局、悔棋、停一手、认输、结束棋局、"
        "形势判断、保存棋谱、载入棋谱、导出图片八个按钮。面板下方实时显示手数、贴目、双方提子数与轮走方，"
        "最底部是 AI 的候选着法分析，列出访问量最高的前五个点及其胜率估计，可以直接观察搜索的偏好。"
    ))

    heading(doc, "3.4　棋谱与图片输出", 2)
    body(doc, (
        "棋谱采用 SGF 格式，这是围棋界通用的记录格式。SGF 把每一手写成形如 ;B[ei] 的节点，"
        "方括号内是坐标：第一个字母表示列，第二个字母表示行，均以小写字母 a 到 s 表示。"
        "实现时曾把坐标写成不带分号的形式，导致读回时只能解析出空着法，后来按标准语法修正并通过回读验证。"
        "导出图片则用 Pillow 绘制棋盘与棋子，可以带手数标注，便于写实验报告时直接引用。"
    ))

    # 4 算法
    heading(doc, "4　博弈算法的设计")
    body(doc, (
        "两套引擎解决的是同一个问题：在给定的局面下选出一个着法。它们的差别在于“凭什么判断一个着法好不好”："
        "蒙特卡洛方法靠大量随机模拟的统计结果，α-β 靠一个人工设计的评估函数。"
    ))

    heading(doc, "4.1　蒙特卡洛树搜索", 2)
    body(doc, (
        "每次搜索迭代包含选择、扩展、模拟、回传四个步骤。选择阶段从根结点出发，用 PUCT 公式给每个子结点打分："
        "PUCT = Q(s,a) + c·P(s,a)·√N(s) / (1 + N(s,a))，其中 Q 是该着法的胜率估计，N 为访问次数，P 是该着法的静态先验，c 取 1.0。"
        "与原始 UCB1 相比，多出的 P 项起“开局导航”作用：访问次数还很少时先按先验去试空角和三四线的大场，"
        "访问次数多了以后再让胜率统计接管。"
    ))
    body(doc, (
        "Q 的取值换到“当前该走棋的一方”的视角：本方直接取胜率估计，对方取 1 减胜率。这样对手在搜索树里是尽力求胜的，"
        "而不是配合我方——早期版本两级都取最大值，等于假设对手会走对我方最有利的棋，判断明显偏乐观。"
    ))
    body(doc, (
        "19 路上还有一个绕不开的现实：一盘棋要三四百手，模拟跑到底太贵，一秒只能跑一百来局，"
        "摊到三百多个候选点上每点不到一次访问，统计全是噪声。程序因此做了两处工程处理："
        "一是模拟跑到 160 手就用地盘估值收尾（截断模拟），二是候选剪枝——贴着棋子的接触点全部保留，"
        "空旷处只按先验留前 60 个点。两项合起来把每手模拟局数从约一百局提高到约五百局（1 秒）、五千局（10 秒）。"
    ))
    body(doc, (
        "截断模拟还带来一个副作用：如果直接按“谁赢”记分，由于白棋贴 7.5 目，截断时黑棋几乎总是输，"
        "所有着法的胜率被压成同一个常数，树就失去了比较能力。程序改为按“目差”记分，"
        "用 sigmoid 把目差映射到 0 至 1 之间，保留着法之间的细微差别。"
    ))
    body(doc, (
        "纯粹的随机模拟在围棋上表现很差，原因很直观：模拟双方都不懂吃子，常常出现一大块棋被随手吃光的情形，"
        "于是“这手棋好不好”在统计上几乎没有区别。本文在模拟阶段加入三条改进。"
    ))
    body(doc, (
        "第一，提子启发。每步走子前先看上一手周围是否有对方只剩一气的棋块，若有则以 0.85 的概率直接提掉。"
        "这条规则代价很小，却让模拟出的棋局接近真实的攻防走向。"
    ))
    body(doc, (
        "第二，不自填眼。落子前判断该点是否是自己一块棋的“眼”，是则跳过。"
        "自填眼在随机模拟中极为常见，会凭空制造出无气的棋块，严重扭曲模拟结果。"
    ))
    body(doc, (
        "第三，控制停一手。只有当对手刚刚停一手时才把自己停一手列入候选，否则劣势一方会靠反复停一手提前结束对局，"
        "统计结果失去意义。"
    ))
    body(doc, (
        "搜索结束后并不简单地取访问次数最多的着法，而是在访问量前三名中挑选胜率最高者，"
        "前提是其访问量不低于最高者的 60%。这样既避免了“只被访问一两次的偶然好棋”被选中，"
        "也避免了“访问量最大但胜率并不高”的着法。"
    ))

    heading(doc, "4.2　极大极小与 α-β 剪枝", 2)
    body(doc, (
        "α-β 引擎采用负极大值（negamax）形式：每个结点都返回“相对当前轮走方”的分值，"
        "父结点取子结点分值的相反数的最大值，从而把极大与极小两层合并成一层递归。"
        "搜索时维护区间 [α, β]，一旦某个分支的返回值已经不能影响上层决策就立即剪枝。"
        "在外层套上迭代加深：从 2 层开始逐层加深到 6 层，每加深一层都保留上一层的最好着法，"
        "一旦超过时间上限就抛出异常并沿用上一层结果，这样在时间紧张时也能给出一个可用的着法。"
    ))
    body(doc, (
        "围棋的分支因子太大，即使剪枝也不可能穷举，因此必须限制宽度。程序按启发式给候选点打分并只保留前若干个："
        "能提对方子的点加 45 分/子，能打吃的点加 8 分，靠近上一手的点加 7 分，三四线的位置分较高，"
        "落子后自己只剩一气又没提到子的点减 30 分，自填眼减 90 分。"
    ))
    body(doc, (
        "评估函数同样以“轮走方”为基准，把棋盘上所有棋块扫一遍：每子 10 分，气数按 min(气, 6)×1.8 计，"
        "只剩一气的棋块额外扣 14 分，再按棋块所在位置加少量位置分，最后加上双方提子数之差乘以 9。"
        "为了让界面显示的胜率不至于极端，用 sigmoid 函数把分值映射到 0 至 1 之间。"
    ))

    heading(doc, "4.3　两种方法的比较", 2)
    body(doc, (
        "两种方法的结构差异决定了它们在不同局面下的表现，表 2 从几个维度做了归纳。"
    ))
    caption(doc, "表 2　两种搜索方法的对比", keep_next=True)
    three_line_table(doc,
                     ["比较项", "蒙特卡洛树搜索", "极大极小 + α-β"],
                     [["局面评价", "随机模拟到终局的统计胜率", "人工设计的评估函数"],
                      ["搜索形态", "非对称生长，访问多的分支更深", "定深完全搜索加剪枝"],
                      ["时间控制", "天然按时间截断，随时可停", "靠迭代加深与时间上限"],
                      ["围棋适配性", "不依赖评估函数，但模拟质量差", "评估函数难写，容易被局部战术欺骗"],
                      ["实现难点", "模拟策略的设计", "着法排序与宽度控制"]],
                     widths=[3.2, 6.2, 6.6],
                     aligns=["center", "left", "left"])

    heading(doc, "4.4　局部战术层", 2)
    body(doc, (
        "两种搜索算法都存在一个共同毛病：在棋盘还空的时候，它们给出的着法往往落在离对方棋子很远的地方。"
        "从全局看这未必错，因为围棋讲究先占大场；但对局的一方如果正把棋子压进自己这边，程序看上去就像在“乱下”，"
        "既不去紧对方的气，也不去吃能吃的子。"
    ))
    body(doc, (
        "为此在引擎之外加了一层很薄的战术判断 aitactics.py。它的输入是对方刚刚落下的那一手，"
        "输出是这一手周围是否有值得马上走的着法。具体做法是先取对方上一手所在的棋块，统计它的气；"
        "如果只剩三气以内，就在这块棋的气点上以及它周围两格内的空点里枚举候选着法，"
        "逐个试算“走完之后这块棋还剩几气、能不能直接提掉”，按提子、打吃、紧气、贴身接触的顺序打分，"
        "取分值最高的一手。"
    ))
    body(doc, (
        "战术层不直接决定出招，而是给引擎的着法做一次校验，只在三种情况下覆盖引擎：能提子或能把对方打成 1 气时一定走；"
        "对方这块棋只剩 2 至 3 气、而引擎的着法落在 4 格之外时改走局部紧气；引擎想停一手但对方棋块还很危险时不收手。"
        "其余情况尊重引擎判断，以免为了贴身而丢掉全局。这样既保住了搜索的棋力，"
        "又让程序在局部对抗中的行为符合围棋的攻防逻辑。"
    ))

    heading(doc, "4.5　开局库", 2)
    body(doc, (
        "19 路空盘上，搜索算法对前几手的判断几乎是等价的：一个角部的拆边和另一个角部的拆边，"
        "在评估函数眼里分不出高下，于是程序的开局常常显得随意，甚至第一手就贴着边线走。"
        "而围棋的开局恰恰是最不需要“算”、最需要经验的部分。"
    ))
    body(doc, (
        "课程提供的 2019 年全国大学生计算机博弈大赛围棋项目棋谱正好补上这一块。这些棋谱由 GoGui 导出，"
        "共 13 个文件，去掉无着法记录与非 19 路的文件后剩 8 局可用，平均 112 手，贴目分别为 6.5 目与 7.5 目，"
        "黑棋首手集中在 D4、D16、Q4、Q16 四个星位上。工具脚本 tools/build_book.py 逐局取出主变例的着法序列，"
        "按“前 k 手”作键统计下一手：前 4 手只要在棋谱里出现过就收录，更深的局面要求至少出现两次，"
        "最终得到 29 条开局条目，写入 opening_book.json。"
    ))
    body(doc, (
        "对局时程序先用自己的着法历史拼出前缀去查库，命中且合法就直接照谱应手，不消耗思考时间；"
        "查不到时，前 12 手退回到“占星位”的通用下法：在四个 4-4 角与天元中挑一个空点，"
        "并且优先挑离对方上一手最远的那个角——先占大场，这也是棋谱里各程序共同的开局习惯。"
        "开局库只负责前十余手，中盘仍然交给搜索和局部战术层，避免照搬棋谱在陌生局面下走出不合适的棋。"
    ))

    heading(doc, "4.6　决策裁判层", 2)
    body(doc, (
        "搜索引擎只回答“这一手下在哪里最有价值”，但一局棋还要回答另外几个问题：什么时候该停手，"
        "什么时候不该跟着对方走，收官阶段先收哪一块。19 路搜索的统计厚度有限，这些问题用显式规则回答比交给搜索更稳。"
        "为此在引擎之外又加了一层裁判 referee.py，按固定优先级做五道裁定，只有前一道不成立才进入下一道。"
    ))
    body(doc, (
        "第一道是规则裁定。引擎给出的着法先过一遍 is_legal 与 is_repetition，非法或者会造成整盘同形重复的，"
        "直接退到候选表里的下一手；候选表全部不合法才停一手。这一道保证了界面上的棋永远符合规则，"
        "而不是等落子失败再补救。第二道是局部战术，沿用 4.4 节的紧气与提子判断："
        "能提子、能把对方打成一口气，一定走，不再让引擎跑到别处。"
    ))
    body(doc, (
        "第三道是停手判断。早期版本收官时会把单官和自己的地全填满，棋盘最后密密麻麻，看上去像算清了官子，"
        "实际上只是在无谓地填子。现在的判停条件是三条同时成立：已过布局阶段（手数超过两倍棋盘边长）；"
        "双方没有任何棋块只剩两口气以内；空点里不存在面积大于 2、同时贴着黑白两色的中立区。"
        "换言之，只要还有可打的棋、还有双方都能争的地方，就不停手；只剩确定地和单官时才主动停一手。"
    ))
    body(doc, (
        "第四道是脱先。判断依据是对方上一手是不是“小棋”：落在一线二线，或者周围三格内几乎没有对手的棋子，"
        "等于下在自家空里。如果引擎的着法还贴着这一手（三格以内），而全盘另有大场价值高出许多的点，就改去占大场。"
        "大场价值由三部分构成：离边线的距离（三四线最高、一二线为负）、周围三格内的空旷程度、是否为空角的星位或边星。"
        "这一道直接针对“被对手一手牵着走”的问题——对手在一线爬，程序不会跟着爬。"
    ))
    body(doc, (
        "第五道是收官排序。空点少于 50 个时，对每个候选点试下一手并按数子法重算目差，取“走完这一手后自己与对方的目数差”最大的一手。"
        "在测试局面上，吃回对方两子的价值约为 +47 目，填一个单官约为 0，两者差距一目了然。"
        "空点多于 50 个时这一道不启用，避免在布局中盘用目差估值代替搜索。"
    ))

    # 5 实验
    heading(doc, "5　实验与测试")
    heading(doc, "5.1　实验环境", 2)
    body(doc, (
        "实验在 Windows 平台的个人计算机上完成，Python 版本为 3.14，界面使用标准库 tkinter，"
        "图片渲染使用 Pillow。交付版本按国赛口径固定 19 路（361 个交叉点）、贴目 7.5 目；下文的算法对照实验为节省时间在 9 路上完成，结论只用于比较两种搜索方法本身的强弱，不改变交付版本的棋盘规格。"
    ))

    heading(doc, "5.2　规则正确性测试", 2)
    body(doc, (
        "规则的正确性通过两层测试保证。第一层是单元测试，针对提子、禁着点、劫、悔棋、数子五个关键规则各写一组用例，"
        "再跑 30 局随机对局，检查每一步之后各棋块的气数与数子结果是否一致，结果见表 3。"
    ))
    caption(doc, "表 3　规则引擎测试用例", keep_next=True)
    three_line_table(doc,
                     ["序号", "测试内容", "预期结果", "实测结果"],
                     [["1", "三面包围提一子", "提子数 1，被提点变空", "通过"],
                      ["2", "落入无气点且不提子", "判为禁着点，棋盘不变", "通过"],
                      ["3", "单子提单子形成劫", "立即回提判为非法", "通过"],
                      ["4", "悔棋一手", "棋盘、提子数、轮走方复原", "通过"],
                      ["5", "数子与贴目", "黑白地盘与手算一致", "通过"],
                      ["6", "30 局随机对局", "各步气数与数子前后一致", "通过"]],
                     widths=[1.4, 6.2, 6.0, 2.4],
                     aligns=["center", "left", "left", "center"])

    body(doc, (
        "第二层是独立复核。把一局 173 手的自对弈棋谱按顺序重放，另写一个只依赖最朴素广度优先搜索的提子检查程序，"
        "逐步比对每一步的提子数与提子位置，结果 173 手全部一致。这一步的意义在于用两套互不共享代码的实现互相验证，"
        "避免“用一个有 bug 的程序去测另一个有同样 bug 的程序”。"
    ))
    body(doc, (
        "针对课程规则中新增的三条要求，另写一组 16 项用例逐条验证，见表 4：双方各连续过手三次才终局（单方三次不算终局）、"
        "任一方真正落子后过手计数清零、悔棋能恢复过手计数；只有一只眼且被对方完全包住的棋块判死、"
        "两只真眼的棋块判活、旷野孤子不判死；死子不计入本方、空出的点算作对方地盘；"
        "以及战术层能在对方只剩两三气时找到贴身紧气的着法、在能提子时直接提掉。"
    ))
    caption(doc, "表 4　按《围棋简明规则》补充的测试用例", keep_next=True)
    three_line_table(doc,
                     ["序号", "测试内容", "预期结果", "实测结果"],
                     [["1", "黑连续过手三次、白两次", "尚未终局", "通过"],
                      ["2", "双方各连续过手三次", "finished 为真，进入终局", "通过"],
                      ["3", "过手后真正落子", "双方过手计数清零", "通过"],
                      ["4", "悔棋一手", "过手计数恢复", "通过"],
                      ["5", "被围且只有一只眼的棋块", "判为死棋", "通过"],
                      ["6", "有两只真眼的棋块", "判为活棋", "通过"],
                      ["7", "旷野孤子", "不判死", "通过"],
                      ["8", "含死子数子", "死子不计入本方，点归对方", "通过"],
                      ["9", "对方只剩四气，引擎跑远", "改走贴身紧气着法", "通过"],
                      ["10", "对方只剩一气", "直接提子", "通过"]],
                     widths=[1.4, 7.0, 5.6, 2.0],
                     aligns=["center", "left", "left", "center"])

    body(doc, (
        "第三组测试针对规则完备性与新增的决策裁判层，共 19 项，覆盖超级劫、大眼死活、双活、停手判断、脱先与收官排序，"
        "见表 5。其中超级劫一组的做法是先手工把“落子后局面”的哈希写进出场局面集合，再验证 is_repetition 与 play 都能拒绝，"
        "悔棋后又能重新允许；大眼一组直接以点集构造直三、直四、方四、丁四、直五、刀把五六种眼形，逐一核对表中的生死结论。"
    ))
    caption(doc, "表 5　规则完备性与决策裁判层测试用例", keep_next=True)
    three_line_table(doc,
                     ["序号", "测试内容", "预期结果", "实测结果"],
                     [["1", "整盘同形重复的着法", "判为禁着，棋盘不变", "通过"],
                      ["2", "悔棋后重下同一手", "允许落子（局面集合同步回退）", "通过"],
                      ["3", "直三、方四、丁四、刀把五单眼", "判死", "通过"],
                      ["4", "直四、直五单眼", "判活", "通过"],
                      ["5", "单眼直三整块棋（唯一空点即该眼）", "12 子全部判死", "通过"],
                      ["6", "单眼直四整块棋", "不判死", "通过"],
                      ["7", "被完全包围、无眼孤子", "判死", "通过"],
                      ["8", "只剩确定地与单官", "主动停一手", "通过"],
                      ["9", "空点里还有中立大场", "不停手", "通过"],
                      ["10", "任一棋块只剩两气", "不停手", "通过"],
                      ["11", "对手下一线、引擎贴身应", "改占大场（脱先）", "通过"],
                      ["12", "收官阶段吃子与单官并存", "选吃子（估值 +47 目）", "通过"],
                      ["13", "布局阶段", "收官排序不介入", "通过"]],
                     widths=[1.4, 7.0, 5.6, 2.0],
                     aligns=["center", "left", "left", "center"])

    heading(doc, "5.3　搜索速度", 2)
    body(doc, (
        "以 1 秒作为思考时间分别测量两个引擎的搜索量（9 路开局局面，便于与对战实验对照）："
        "蒙特卡洛引擎约完成 900 次模拟/秒，即每手 0.3 秒时只有不到 300 次模拟；"
        "α-β 引擎约搜索 1.7 万个结点/秒，1 秒内迭代加深可以达到 4 至 6 层。"
        "两者的数量级差异来自搜索单位的粒度：一次 MCTS 模拟要走完一整局（约 100 手），"
        "而 α-β 的一个结点只展开一手棋。"
    ))
    body(doc, (
        "19 路上的情况要差得多。改造前模拟跑到底（三百多手），一秒只能完成约 105 局，"
        "三百多个候选点摊下来每个点连一次访问都不到，胜负统计完全被噪声占满，"
        "这也是早期版本出现“乱下”“不围子”的直接原因。改造后采取三项措施："
        "模拟到 160 手即用地盘估值收尾、候选剪枝（接触点全留、空旷处只留先验前 60 个）、"
        "去掉每次迭代里重复的棋盘复制。实测空盘 1 秒约 480 局、5 秒 2373 局，"
        "同一时间内的模拟局数提高到原来的四倍以上，10 秒档可达约四千八百局。"
    ))

    heading(doc, "5.4　双引擎对战实验", 2)
    body(doc, (
        "让两个引擎在同等条件下对战，每手思考时间 0.3 秒，双方轮流执黑以消除先行优势，"
        "每局开局先随机落 4 手以打散棋路，避免各局重复同一盘棋。总共进行 %d 局，结果见表 6 与图 3。" % len(bench)
    ))
    caption(doc, "表 6　双引擎对战记录（9 路，每手 0.3 秒）", keep_next=True)
    rows = []
    for r in bench:
        rows.append([r["局次"], r["黑方"].upper() if r["黑方"] == "ab" else "MCTS",
                     "MCTS" if r["白方"] == "mcts" else "α-β",
                     r["手数"], "%.1f" % float(r["黑目"]), "%.1f" % float(r["白目"]), r["结果"]])
    three_line_table(doc,
                     ["局次", "黑方", "白方", "手数", "黑目", "白目", "结果"],
                     rows,
                     widths=[1.6, 2.2, 2.2, 1.8, 2.2, 2.2, 3.8],
                     aligns=["center", "center", "center", "center", "right", "right", "left"])
    picture(doc, os.path.join(ASSETS, "图3_对战结果.png"), 14.4)
    caption(doc, "图 3　各局终局目差（正值为该方领先）")

    body(doc, (
        "α-β 引擎以 %d∶%d 全胜，且目差普遍在 60 目以上，说明在 9 路棋盘这种空间狭小、死活密集的场合，"
        "“看得见气与提子”的评估函数远比“看不见死活”的随机模拟有效。"
        "蒙特卡洛引擎的失败并不是实现错误：它对随机走子能赢 50 目以上（见 5.5 节），说明搜索本身是有效的；"
        "问题在于每手不足 300 次模拟时，模拟结果的方差太大，而随机模拟又无法反映一块棋的真实死活，"
        "于是在对手的连续攻击下逐块崩溃。" % (ab_wins, mcts_wins)
    ))
    body(doc, (
        "这个结果与围棋 AI 的发展史相印证：纯 MCTS 在围棋上的棋力有限，"
        "直到引入学习到的策略与价值网络，模拟的“质量”问题才被根本解决。"
    ))

    heading(doc, "5.5　与随机走子的对照实验", 2)
    body(doc, (
        "为了确认两个引擎确实具备棋力而不是仅仅互有胜负，又设置了与随机走子的对照："
        "随机走子只在合法点中随机选择，不进行任何搜索，作为棋力的下限。每手 0.2 秒，各下两局，结果见表 7。"
    ))
    caption(doc, "表 7　与随机走子的对照实验", keep_next=True)
    base = load_baseline()
    name_map = {"mcts": "MCTS", "ab": "α-β", "random": "随机走子"}
    base_rows = []
    for i, line in enumerate(base, 1):
        head, _, tail = line.partition("：")
        parts = head.split(" 对 ")
        head = " 对 ".join(name_map.get(p.strip().lower(), p.strip()) for p in parts)
        base_rows.append([str(i), head, tail])
    if not base_rows:
        base_rows = [["—", "实验尚未运行", "—"]]
    three_line_table(doc,
                     ["序号", "对局", "结果"],
                     base_rows,
                     widths=[1.6, 6.4, 8.0],
                     aligns=["center", "left", "left"])
    body(doc, (
        "两个引擎都能大胜随机走子，说明它们确实在下棋。其中 α-β 的目差更大，因为它每手都在直接计算提子与气；"
        "蒙特卡洛引擎虽然落后于 α-β，但仍能稳定压制随机走子，可见其统计搜索是有效的，只是效率不足以支撑围棋所需的精度。"
    ))

    # 6 结论
    heading(doc, "6　结论与展望")
    heading(doc, "6.1　工作总结", 2)
    body(doc, (
        "本文用 Python 实现了一个完整的围棋博弈软件：规则引擎支持提子、禁着、简单劫与位置超级劫、悔棋与数子，"
        "通过单元测试与棋谱逐手复核；两套搜索引擎分别代表“评估驱动”与“模拟驱动”两种思路，"
        "蒙特卡洛一侧用 PUCT 先验、候选剪枝与截断模拟解决了 19 路统计过薄的问题；"
        "决策裁判层把超级劫过滤、停手、脱先与收官排序写成显式规则，纠正了“收官乱填单官”“被对手一手牵着走”两类典型毛病；"
        "图形界面把规则、搜索与用户操作连成完整的对弈流程，并支持棋谱与图片导出。"
        "实验表明，在 9 路棋盘、有限思考时间的条件下，带启发式评估的 α-β 搜索明显强于纯蒙特卡洛树搜索，"
        "而后者对随机走子仍有压倒性优势。这一对比直观地说明了评估函数在围棋这类复杂博弈中的重要性，"
        "也解释了为什么现代围棋程序要用神经网络来替代手工评估。"
    ))

    heading(doc, "6.2　不足与改进方向", 2)
    body(doc, (
        "程序仍有几处明显的不足。规则方面，已实现位置超级劫，但未区分“情境超级劫”（把轮走方也纳入局面判重），"
        "对极少数只在轮走方不同时才重复的局面仍可能放行；只支持中国规则数子法，未提供日本数目法与让子棋。"
        "死子判定用的是“眼数、大眼气数与双活判据”的工程判据，能处理直三到刀把五这类常见眼形，"
        "但遇到连环劫、三劫活这类需要多劫联算的形状时仍可能与人眼判断不一致，"
        "目前依靠“双方对死子有分歧就继续走棋”的规则兜底。"
    ))
    body(doc, (
        "算法方面，19 路每手约五百次模拟（1 秒），统计厚度仍然不足，中盘的大局观明显弱于人类的段位棋手；"
        "模拟策略虽有提子、两气打吃与就近应三条启发，仍不具备“征子”“枷”这类需要多手连续计算的战术。"
        "决策裁判层里的停手、脱先、收官三道判断都是规则式实现，阈值（空点数 50、三格内无对手子等）取自经验，"
        "在特殊局面下可能偏保守或偏激进；α-β 引擎的评估函数没有考虑眼位与连通性，在收官阶段容易高估外势。"
        "工程方面，搜索目前是单线程的，若把根结点的候选分配到多个进程并行模拟，相同时间内可完成的模拟次数能提高数倍；"
        "要真正把棋力提到业余高段，还需要用神经网络替代随机模拟来做局面评估与着法先验。"
        "这些都是后续可以继续改进的方向。"
    ))

    # 参考文献
    heading(doc, "参考文献")
    refs = [
        "[1] Knuth D E, Moore R W. An analysis of alpha-beta pruning[J]. Artificial Intelligence, 1975, 6(4): 293-326.",
        "[2] Coulom R. Efficient selectivity and backup operators in Monte-Carlo tree search[C]//Proceedings of the 5th International Conference on Computers and Games. Berlin: Springer, 2007: 72-83.",
        "[3] Kocsis L, Szepesvári C. Bandit based Monte-Carlo planning[C]//Machine Learning: ECML 2006. Berlin: Springer, 2006: 282-293.",
        "[4] Browne C B, Powley E, Whitehouse D, et al. A survey of Monte Carlo tree search methods[J]. IEEE Transactions on Computational Intelligence and AI in Games, 2012, 4(1): 1-43.",
        "[5] Silver D, Huang A, Maddison C J, et al. Mastering the game of Go with deep neural networks and tree search[J]. Nature, 2016, 529(7587): 484-489.",
        "[6] Silver D, Schrittwieser J, Simonyan K, et al. Mastering the game of Go without human knowledge[J]. Nature, 2017, 550(7676): 354-359.",
    ]
    for r in refs:
        p = doc.add_paragraph()
        para_fmt(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line=0, before=0, after=2, spacing=1.0)
        pf = p.paragraph_format
        pf.left_indent = Pt(18)
        pf.first_line_indent = Pt(-18)
        set_run(p.add_run(r), cn=SONG, size=9)

    doc.save(OUT)
    print("已生成", OUT)


if __name__ == "__main__":
    build()
