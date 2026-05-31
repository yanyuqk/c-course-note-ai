# -*- coding: utf-8 -*-
import os
import sys
import unittest
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ds_diagram_generator import (
    parse_mermaid_blocks,
    embed_mermaid_in_note,
    strip_existing_diagrams,
    validate_and_fix_mermaid,
)


class TestParseMermaidBlocks(unittest.TestCase):

    def test_parse_with_title_and_c_code(self):
        raw = '### 单链表节点结构\n```c\ntypedef struct LNode {\n    int data;\n    struct LNode *next;\n} LNode;\n```\n```mermaid\nflowchart LR\n    A --> B\n```'
        blocks = parse_mermaid_blocks(raw)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0]["title"], "单链表节点结构")
        self.assertIn("flowchart LR", blocks[0]["code"])
        self.assertIn("typedef struct", blocks[0]["c_code"])

    def test_parse_with_title_no_c_code(self):
        raw = '### 冒泡排序过程\n```mermaid\nflowchart LR\n    A --> B\n```'
        blocks = parse_mermaid_blocks(raw)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0]["title"], "冒泡排序过程")
        self.assertEqual(blocks[0]["c_code"], "")

    def test_parse_multiple_blocks(self):
        raw = '### 图1\n```c\nstruct X {};\n```\n```mermaid\ngraph LR\n    A --> B\n```\n### 图2\n```mermaid\ngraph TD\n    C --> D\n```'
        blocks = parse_mermaid_blocks(raw)
        self.assertEqual(len(blocks), 2)
        self.assertIn("struct X", blocks[0]["c_code"])
        self.assertEqual(blocks[1]["c_code"], "")

    def test_parse_without_titles(self):
        raw = '```mermaid\ngraph TD\n    A --> B\n```'
        blocks = parse_mermaid_blocks(raw)
        self.assertEqual(len(blocks), 1)
        self.assertIn("graph TD", blocks[0]["code"])
        self.assertEqual(blocks[0]["c_code"], "")

    def test_parse_empty(self):
        blocks = parse_mermaid_blocks("没有mermaid代码")
        self.assertEqual(len(blocks), 0)

    def test_parse_strips_whitespace(self):
        raw = '### 标题\n```mermaid\n  graph LR\n    A --> B\n  \n```\n'
        blocks = parse_mermaid_blocks(raw)
        self.assertEqual(len(blocks), 1)
        self.assertNotIn("  \n", blocks[0]["code"])


class TestEmbedMermaidInNote(unittest.TestCase):

    def test_embed_with_c_code_into_existing_section(self):
        note = "# Title\n\n## 核心知识点详解\n\n一些内容\n\n## 其他章节\n\n更多"
        blocks = [{"title": "单链表", "code": "flowchart LR\n    A --> B", "c_code": "typedef struct LNode { int data; } LNode;"}]
        result = embed_mermaid_in_note(note, blocks)
        self.assertIn("flowchart LR", result)
        self.assertIn("单链表", result)
        self.assertIn("typedef struct", result)
        self.assertIn("Mermaid", result)

    def test_embed_without_c_code(self):
        note = "# Title\n\n## 核心知识点详解\n\n一些内容"
        blocks = [{"title": "排序", "code": "flowchart LR\n    A --> B", "c_code": ""}]
        result = embed_mermaid_in_note(note, blocks)
        self.assertIn("flowchart LR", result)
        self.assertNotIn("```c", result)

    def test_embed_no_matching_section(self):
        note = "# Title\n\n没有核心知识点章节"
        blocks = [{"title": "测试图", "code": "graph TD\n    C --> D", "c_code": ""}]
        result = embed_mermaid_in_note(note, blocks)
        self.assertIn("知识点图表", result)
        self.assertIn("graph TD", result)

    def test_embed_empty_blocks(self):
        note = "# Title\n\n内容"
        result = embed_mermaid_in_note(note, [])
        self.assertEqual(result, note)

    def test_embed_multiple_blocks_mixed(self):
        note = "## 核心知识点详解\n\n内容"
        blocks = [
            {"title": "链表", "code": "flowchart LR\n    A --> B", "c_code": "struct LNode {};"},
            {"title": "排序", "code": "flowchart LR\n    C --> D", "c_code": ""},
        ]
        result = embed_mermaid_in_note(note, blocks)
        self.assertIn("链表", result)
        self.assertIn("排序", result)
        self.assertIn("struct LNode", result)
        self.assertIn("flowchart LR", result)


class TestStripExistingDiagrams(unittest.TestCase):

    def test_strip_blockquote_with_c_and_mermaid(self):
        note = "# Title\n\n## 核心知识点详解\n\n> **本课时知识点图表（Mermaid，自动生成）**\n> \n> #### 链表\n>\n> ```c\n> struct LNode {};\n> ```\n>\n> ```mermaid\n> flowchart LR\n>     A --> B\n> ```\n>\n\n正文内容"
        result = strip_existing_diagrams(note)
        self.assertNotIn("Mermaid", result)
        self.assertNotIn("struct LNode", result)
        self.assertNotIn("flowchart", result)
        self.assertIn("正文内容", result)
        self.assertIn("核心知识点详解", result)

    def test_strip_standalone_mermaid_blocks(self):
        note = "# Title\n\n## 知识点图表\n\n### 链表\n\n```c\nstruct X {};\n```\n\n```mermaid\ngraph LR\n    A --> B\n```\n\n## 下一个章节\n\n正文"
        result = strip_existing_diagrams(note)
        self.assertNotIn("mermaid", result)
        self.assertNotIn("知识点图表", result)
        self.assertNotIn("struct X", result)
        self.assertIn("下一个章节", result)
        self.assertIn("正文", result)

    def test_strip_no_diagrams(self):
        note = "# Title\n\n## 核心知识点详解\n\n这是普通内容\n\n## 另一个章节\n\n更多内容"
        result = strip_existing_diagrams(note)
        self.assertEqual(result, note)

    def test_strip_preserves_non_diagram_c_code(self):
        note = "# Title\n\n## 代码示例\n\n```c\nint main() { return 0; }\n```\n\n正文"
        result = strip_existing_diagrams(note)
        self.assertIn("int main", result)
        self.assertIn("正文", result)

    def test_strip_preserves_non_diagram_content(self):
        note = "# 线性链表\n\n## 核心知识点详解\n\n链表是一种线性结构\n\n```mermaid\ngraph LR\n    A --> B\n```\n\n### 3.1 定义\n\n定义内容"
        result = strip_existing_diagrams(note)
        self.assertIn("链表是一种线性结构", result)
        self.assertIn("3.1 定义", result)
        self.assertIn("定义内容", result)
        self.assertNotIn("mermaid", result)


class TestValidateAndFixMermaid(unittest.TestCase):

    def test_fix_chinese_parentheses(self):
        code = 'flowchart LR\n    subgraph 初始状态（栈中有两个元素）\n        A --> B\n    end'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("（", fixed)
        self.assertNotIn("）", fixed)
        self.assertIn("初始状态", fixed)
        self.assertTrue(len(fixes) > 0)

    def test_fix_chinese_colon(self):
        code = 'flowchart LR\n    A["数据：10"] --> B'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("：", fixed)
        self.assertIn("数据:10", fixed)

    def test_fix_chinese_semicolon(self):
        code = 'flowchart LR\n    A["p->next = q；"] --> B'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("；", fixed)
        self.assertIn("p->next = q;", fixed)

    def test_fix_chinese_comma(self):
        code = 'flowchart LR\n    A["a，b"] --> B'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("，", fixed)
        self.assertIn("a,b", fixed)

    def test_fix_subgraph_parentheses_to_underscore(self):
        code = 'flowchart LR\n    subgraph 初始状态（栈中有两个元素）\n        A --> B\n    end'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("（", fixed)
        self.assertNotIn("）", fixed)

    def test_fix_direction_in_subgraph(self):
        code = 'flowchart LR\n    subgraph 步骤1\n    direction LR\n        A --> B\n    end'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("direction LR", fixed)
        self.assertIn("flowchart LR", fixed)

    def test_fix_classdef_subgraph_same_line(self):
        code = 'flowchart LR\n    classDef data fill:#fff subgraph 步骤1\n        A --> B\n    end'
        fixed, fixes = validate_and_fix_mermaid(code)
        lines = fixed.split("\n")
        classdef_lines = [l for l in lines if 'classDef' in l]
        subgraph_lines = [l for l in lines if 'subgraph' in l]
        for cl in classdef_lines:
            self.assertNotIn('subgraph', cl)
        for sl in subgraph_lines:
            self.assertNotIn('classDef', sl)

    def test_add_missing_classdef(self):
        code = 'flowchart LR\n    A["test"]:::data --> B'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertIn("classDef data", fixed)
        self.assertIn("classDef active", fixed)

    def test_no_fix_needed_for_valid_code(self):
        code = 'flowchart LR\n    classDef data fill:#fff,stroke:#165DFF,stroke-width:2px,color:#165DFF\n    A["test"]:::data --> B["next"]:::data'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertEqual(len(fixes), 0)

    def test_fix_combined_errors(self):
        code = 'flowchart LR\n    classDef data fill:#fff\n    subgraph 初始状态（栈）\n    direction LR\n        A["数据：10；"]:::data --> B\n    end'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("（", fixed)
        self.assertNotIn("）", fixed)
        self.assertNotIn("：", fixed)
        self.assertNotIn("；", fixed)
        self.assertNotIn("direction LR", fixed)

    def test_fix_subgraph_with_english_parentheses(self):
        code = 'flowchart LR\n    subgraph 初始状态(stack)\n        A --> B\n    end'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("(stack)", fixed)

    def test_fix_subgraph_with_equals_sign(self):
        code = 'flowchart LR\n    subgraph 队满逻辑示例_MAXQSIZE=6\n        A --> B\n    end'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("MAXQSIZE=6", fixed)
        self.assertIn("MAXQSIZE_6", fixed)

    def test_fix_arrow_label_with_percent(self):
        code = 'flowchart LR\n    F -.->|"(5+1)%6=0"| A'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("%6=0", fixed)
        self.assertIn("%%6==0", fixed)

    def test_fix_arrow_label_with_equals(self):
        code = 'flowchart LR\n    A -->|"p->next=q"| B'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertIn("p->next==q", fixed)

    def test_fix_real_queue_example(self):
        code = (
            'flowchart LR\n'
            '  classDef data fill:#fff,stroke:#165DFF,stroke-width:2px,color:#165DFF\n'
            '  classDef active fill:#FF7D00,stroke:#FF7D00,stroke-width:3px,color:#fff\n'
            '  classDef new fill:#00B42A,stroke:#00B42A,stroke-width:2px,color:#fff\n'
            '  classDef null fill:#86909C,stroke:#86909C,stroke-width:1px,color:#fff\n'
            '  subgraph 队满逻辑示例_MAXQSIZE=6\n'
            '      A["[0]<br/>front"]:::active\n'
            '      B["[1]"]:::data\n'
            '      F["[5]<br/>rear"]:::new\n'
            '      A --> B --> F\n'
            '      F -.->|"rear+1后取余等于front<br/>(5+1)%6=0"| A\n'
            '  end'
        )
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("MAXQSIZE=6", fixed)
        self.assertNotIn("%6=0", fixed)
        self.assertIn("MAXQSIZE_6", fixed)
        self.assertIn("%%6==0", fixed)

    def test_fix_subgraph_with_hash(self):
        code = 'flowchart LR\n    subgraph 哈希表#桶1\n        A --> B\n    end'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("#桶", fixed)
        self.assertIn("No桶", fixed)

    def test_fix_subgraph_with_ampersand(self):
        code = 'flowchart LR\n    subgraph A&B\n        A --> B\n    end'
        fixed, fixes = validate_and_fix_mermaid(code)
        self.assertNotIn("A&B", fixed)
        self.assertIn("AAndB", fixed)


if __name__ == "__main__":
    unittest.main()
