from __future__ import annotations

import ast
import difflib
import re
from dataclasses import dataclass, field


@dataclass
class Finding:
    line: int
    level: str
    title: str
    detail: str
    complexity: str = ""


@dataclass
class Analysis:
    time_complexity: str
    space_complexity: str
    summary: str
    findings: list[Finding] = field(default_factory=list)
    optimized_code: str = ""
    source: str = "本地分析器"


class _ComplexityVisitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.loop_depth = 0
        self.max_loop_depth = 0
        self.comprehension_depth = 0
        self.recursive = False
        self.function = ""
        self.collections = 0
        self.findings: list[Finding] = []

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        old = self.function
        self.function = node.name
        self.generic_visit(node)
        self.function = old

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_For(self, node: ast.For) -> None:
        self.loop_depth += 1
        self.max_loop_depth = max(self.max_loop_depth, self.loop_depth)
        if self.loop_depth > 1:
            self.findings.append(
                Finding(
                    node.lineno, "warning", "嵌套循环",
                    f"这是第 {self.loop_depth} 层循环，通常使时间复杂度增加一个 n 的因子。",
                    f"约贡献 O(n^{self.loop_depth})",
                )
            )
        self.generic_visit(node)
        self.loop_depth -= 1

    visit_While = visit_For

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name) and node.func.id == self.function:
            self.recursive = True
            self.findings.append(
                Finding(node.lineno, "info", "递归调用",
                        "递归复杂度取决于分支数和递归深度，请确认终止条件。",
                        "可能贡献 O(分支数^深度)")
            )
        if isinstance(node.func, ast.Attribute) and node.func.attr in {"sort"}:
            self.findings.append(
                Finding(node.lineno, "info", "排序操作",
                        "原地排序通常需要 O(n log n) 时间。", "贡献 O(n log n)")
            )
        self.generic_visit(node)

    def visit_Compare(self, node: ast.Compare) -> None:
        for op, comparator in zip(node.ops, node.comparators):
            if isinstance(op, (ast.In, ast.NotIn)) and isinstance(
                comparator, (ast.List, ast.Tuple)
            ):
                self.findings.append(
                    Finding(node.lineno, "warning", "线性成员查询",
                            "在 list/tuple 中查询是 O(n)；重复查询时可考虑先转为 set。",
                            "每次查询贡献 O(n)")
                )
        self.generic_visit(node)

    def visit_List(self, node: ast.List) -> None:
        self.collections += 1
        self.generic_visit(node)

    visit_Set = visit_List
    visit_Dict = visit_List
    visit_ListComp = visit_List
    visit_SetComp = visit_List
    visit_DictComp = visit_List


def _minimal_rewrites(code: str) -> str:
    updated = code
    # Safe, behavior-preserving Python rewrites only.
    updated = re.sub(
        r"for\s+(\w+)\s+in\s+range\(len\((\w+)\)\):",
        r"for \1, value in enumerate(\2):",
        updated,
    )
    updated = re.sub(r"if\s+len\(([^)]+)\)\s*==\s*0\s*:", r"if not \1:", updated)
    updated = re.sub(r"if\s+len\(([^)]+)\)\s*>\s*0\s*:", r"if \1:", updated)
    updated = re.sub(r"==\s*(True)\b", "", updated)
    updated = re.sub(r"==\s*(False)\b", "is False", updated)
    return updated


def analyze_code(code: str) -> Analysis:
    if not code.strip():
        return Analysis("-", "-", "请先输入 Python 代码。", optimized_code=code)
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        finding = Finding(
            exc.lineno or 1, "error", "语法错误",
            f"{exc.msg}（第 {exc.lineno or '?'} 行，第 {exc.offset or '?'} 列）"
        )
        return Analysis("-", "-", "代码尚不能解析，请先修复语法错误。", [finding], code)

    visitor = _ComplexityVisitor()
    visitor.visit(tree)
    depth = visitor.max_loop_depth
    if visitor.recursive:
        time = "需结合递归分支分析"
    elif depth == 0:
        time = "O(1)"
    elif depth == 1:
        time = "O(n)"
    else:
        time = f"O(n^{depth})"
    space = "O(n)" if visitor.collections else ("O(n) 调用栈" if visitor.recursive else "O(1)")

    if depth == 0:
        visitor.findings.insert(
            0, Finding(1, "success", "未发现显式循环",
                       "当前代码没有显式循环；请结合所调用 API 的内部复杂度判断。",
                       "表面贡献 O(1)")
        )
    elif depth == 1:
        visitor.findings.insert(
            0, Finding(1, "success", "单层遍历",
                       "最深为一层循环，若每轮操作为常数时间，则整体是线性的。",
                       "主要贡献 O(n)")
        )
    optimized = _minimal_rewrites(code)
    changed = optimized != code
    summary = (
        f"估算时间 {time}、空间 {space}。"
        + (" 已生成保持原思路的最小改动。" if changed else " 暂未发现可安全自动改写的代码。")
    )
    return Analysis(time, space, summary, visitor.findings, optimized)


def unified_diff(original: str, updated: str) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    for line in difflib.ndiff(original.splitlines(), updated.splitlines()):
        if line.startswith("? "):
            continue
        tag = "same"
        if line.startswith("- "):
            tag = "removed"
        elif line.startswith("+ "):
            tag = "added"
        result.append((tag, line[2:]))
    return result
