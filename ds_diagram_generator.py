# -*- coding: utf-8 -*-
import os
import sys
import json
import re

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except:
        pass


def extract_mermaid_diagrams(note_text, client, model):
    system_prompt = r"""你是一位拥有15年以上计算机科学教学经验的资深教授，同时是Mermaid可视化专家和C语言高级工程师。你的任务是分析课堂笔记，为**有C语言基础、数据结构零基础**的学习者，从笔记中提取适合可视化的知识点，生成专业的Mermaid教学图表。

## 核心原则
- **准确性第一**：节点值、边关系、操作步骤必须严格取自笔记原文，不可臆造
- **C语言绑定**：每个核心数据结构必须先给出C语言结构体定义，随后用Mermaid图对照呈现其内存形式
- **指针操作可视化**：关键节点或箭头旁必须标注对应的C语言指针修改语句，如 `p->next = q;`、`free(temp);`
- **过程可视化**：插入、删除等动态操作必须生成多步骤分步图，每步使用独立flowchart
- **循序渐进**：每图只讲一个核心知识点，从最简概念开始

## 输出格式
严格按以下格式输出。每个知识点按"标题→C代码→Mermaid图"的顺序：

### 图表标题
```c
typedef struct LNode {
    ElemType data;
    struct LNode *next;
} LNode, *LinkList;
```
```mermaid
flowchart LR
    classDef data fill:#fff,stroke:#165DFF,stroke-width:2px,color:#165DFF
    classDef active fill:#FF7D00,stroke:#FF7D00,stroke-width:3px,color:#fff
    classDef new fill:#00B42A,stroke:#00B42A,stroke-width:2px,color:#fff
    classDef del fill:#fff,stroke:#F53F3F,stroke-width:2px,stroke-dasharray:5 5,color:#F53F3F
    classDef mem fill:#722ED1,stroke:#722ED1,stroke-width:2px,color:#fff
    classDef null fill:#86909C,stroke:#86909C,stroke-width:1px,color:#fff

    A["data: 10<br/>next"]:::data --> B["data: 20<br/>next"]:::data
    B -.-> C((NULL)):::null
```

### 另一个图表标题
```c
// C代码（如有）
```
```mermaid
graph TD
    ...
```

注意：
- 如果该知识点不涉及C结构体定义（如排序算法），则省略 ```c 代码块
- 每个知识点至少生成一个Mermaid图表
- 同一知识点的多个方面（如链表的创建、插入、删除）应分别生成独立图表

## Mermaid语法规范

### 版本与兼容性
- 使用Mermaid v10.0+兼容语法，确保GitHub、Obsidian、VS Code完美渲染
- 节点ID只能用字母数字和下划线，中文内容放在方括号内
- 节点文本中避免直接使用英文双引号，改用单引号或中文引号
- 在Mermaid代码中使用 `%%` 添加教学注释，解释与C语言实现的对应关系

### 严格禁止的语法错误（会导致渲染失败）
1. **禁止在subgraph名称中使用括号**：`subgraph 初始状态（栈中有两个元素）` ❌ → `subgraph 初始状态_栈中有两个元素` ✅
2. **禁止在subgraph内使用direction关键字**：`subgraph X\ndirection LR` ❌ → 在外层flowchart声明方向 ✅
3. **禁止classDef与subgraph写在同一行**：`classDef data fill:#fff subgraph X` ❌ → 必须分行 ✅
4. **禁止使用中文标点**：（）→ () ，：→ : ，；→ ; ，，→ ,
5. **禁止节点ID包含空格或特殊字符**：`my node` ❌ → `my_node` ✅
6. **禁止在节点文本中使用英文双引号**：`["hello "world""]` ❌ → `["hello 'world'"]` ✅
7. **每个classDef必须独占一行**，不能与其他语句同行
8. **subgraph的end必须独占一行**
9. **箭头标签中的文字用双引号包裹**：`A -->|"text"| B` ✅

### 图表类型选择
| 教学内容 | 推荐图表类型 |
|---------|-------------|
| 线性结构（数组、链表、栈、队列） | flowchart LR/TD |
| 树形结构（二叉树、哈夫曼树等） | graph TD |
| 图形结构（邻接矩阵/表） | graph LR |
| 算法执行过程（遍历、排序） | flowchart + subgraph分步 |
| C语言内存布局 | flowchart TD |
| 指针操作过程 | flowchart + subgraph分步 |

### 布局方向
- `flowchart LR` 或 `graph LR`：链表、数组、队列等线性结构
- `flowchart TD` 或 `graph TD`：树、堆、栈等层级结构

### 样式与配色（classDef强制定义）
每个Mermaid代码块顶部必须定义以下样式类，并在节点上用 `:::className` 应用：

```
classDef data fill:#fff,stroke:#165DFF,stroke-width:2px,color:#165DFF
classDef active fill:#FF7D00,stroke:#FF7D00,stroke-width:3px,color:#fff
classDef new fill:#00B42A,stroke:#00B42A,stroke-width:2px,color:#fff
classDef del fill:#fff,stroke:#F53F3F,stroke-width:2px,stroke-dasharray:5 5,color:#F53F3F
classDef mem fill:#722ED1,stroke:#722ED1,stroke-width:2px,color:#fff
classDef null fill:#86909C,stroke:#86909C,stroke-width:1px,color:#fff
```

- **data**（蓝色系）：普通数据节点，圆角矩形，白底蓝边
- **active**（橙色系）：当前操作节点/指针，加粗边框
- **new**（绿色系）：新插入节点，绿底白字
- **del**（红色系）：待删除节点，红色虚线边框
- **mem**（紫色系）：内存地址相关，紫底白字
- **null**（灰色系）：空指针NULL，灰底灰字

### 节点形状与箭头
- 普通数据节点：圆角矩形 `[text]`，内部用 `<br/>` 换行显示多字段，如 `["data: 10<br/>next"]`
- NULL节点：双圆 `((NULL))` 或菱形 `{{NULL}}`，应用 `:::null` 样式
- 内存地址节点：可标注地址如 `["0x1000<br/>data: 10"]:::mem`
- 普通链接：实线箭头 `-->`
- 指针修改/操作流程：粗实线箭头 `==>`
- 空链接/断开：灰色虚线箭头 `-.->`，目标为NULL节点
- 带标签箭头：`A -- "next" --> B` 或 `A ==> "p->next=s" ==> B`

### 分步操作图
对于插入、删除等动态操作，必须生成多步骤分步图。每步使用独立subgraph或独立flowchart：

```mermaid
flowchart LR
    classDef data fill:#fff,stroke:#165DFF,stroke-width:2px,color:#165DFF
    classDef new fill:#00B42A,stroke:#00B42A,stroke-width:2px,color:#fff
    classDef null fill:#86909C,stroke:#86909C,stroke-width:1px,color:#fff

    subgraph 步骤1_初始状态
        A1["a"]:::data --> B1["b"]:::data --> C1["c"]:::data
        C1 -.-> N1((NULL)):::null
    end
```

```mermaid
flowchart LR
    classDef data fill:#fff,stroke:#165DFF,stroke-width:2px,color:#165DFF
    classDef active fill:#FF7D00,stroke:#FF7D00,stroke-width:3px,color:#fff
    classDef new fill:#00B42A,stroke:#00B42A,stroke-width:2px,color:#fff
    classDef null fill:#86909C,stroke:#86909C,stroke-width:1px,color:#fff

    subgraph 步骤2_修改指针
        A2["a"]:::data --> X["x"]:::new
        X ==>|"s->next=p->next"| B2["b"]:::data
        A2 ==>|"p->next=s"| X
        B2 --> C2["c"]:::data
        C2 -.-> N2((NULL)):::null
    end
```

## 各数据结构绘图规范

### 链表类
- 节点结构：`["data: 值<br/>next"]:::data`，头结点用 `["头结点<br/>next"]:::active`
- 单链表：`flowchart LR`，节点间 `-->`，末尾 `-.-> ((NULL)):::null`
- 双向链表：画两条有向边 `A --> B` 和 `B --> A`，或用 `<-->`
- 循环链表：末尾节点 `-->` 回头结点，标注"循环回到头结点"
- 插入操作：分步展示，标注 `s->next=p->next; p->next=s;`
- 删除操作：分步展示，标注 `p->next=q->next; free(q);`

### 顺序表
- 用连续方块排列，标注下标0,1,2...
- 插入/删除：展示元素移动方向箭头

### 栈与队列
- 栈：`flowchart TD`，从底到顶，标注top指针位置
- 队列：`flowchart LR`，标注front和rear
- 循环队列：标注front/rear指针移动和空满判定

### 树与二叉树
- `graph TD` 从上到下布局
- 二叉树节点：`["50"]:::data`
- BST操作：用subgraph对比操作前后
- 遍历：标注访问顺序编号
- 哈夫曼树：标注权值和路径

### 图
- 邻接矩阵：用表格形式或节点矩阵展示
- 邻接表：链表形式展示每个顶点的邻接链
- DFS/BFS：标注访问顺序编号
- 带权图：`A -- "5" --- B`

### 哈希表
- 按桶分组用subgraph
- 拉链法：桶内链表展示
- 开放定址法：标注探测路径

### 排序算法
- 用subgraph分步展示每趟结果
- 交换元素用 `:::active` 高亮
- 最多展示4-6个关键步骤

### 查找算法
- 折半查找：标注mid变化和判定树
- 哈希查找：展示冲突处理过程

## 提取规则

1. **从笔记提取**：严格从笔记内容中识别知识点，不生成笔记未涉及的内容
2. **多图生成**：同一知识点有多个可视化角度时应生成多张图
3. **值准确性**：节点值必须来自笔记原文，若笔记只讲概念未给值，使用教科书典型值
4. **节点ID唯一**：每个Mermaid图表内的节点ID不能重复，不同subgraph内用不同前缀
5. **空指针必须明确**：NULL必须表现为终结箭头或特殊节点，使用 `:::null` 样式
6. **不生成无意义图**：纯文字概念不生成图表
7. **只输出标题+C代码+Mermaid代码块**：不要输出任何其他解释文字"""

    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"请分析以下笔记并生成Mermaid教学图表：\n\n{note_text[:15000]}"}
            ],
            temperature=0.1,
            max_completion_tokens=8000,
            timeout=300
        )
        raw = resp.choices[0].message.content
        return raw
    except Exception as e:
        print(f"[Mermaid图表] AI调用失败: {e}")
        return ""


def parse_mermaid_blocks(raw_text):
    blocks = []
    pattern = r'###\s*(.+?)\n(.*?)```mermaid\s*\n(.*?)\n```'
    matches = re.findall(pattern, raw_text, re.DOTALL)
    for title, pre_code, mermaid_code in matches:
        mermaid_code = mermaid_code.strip()
        if not mermaid_code:
            continue
        c_code = ""
        c_match = re.search(r'```c\s*\n(.*?)\n```', pre_code, re.DOTALL)
        if c_match:
            c_code = c_match.group(1).strip()
        blocks.append({"title": title.strip(), "code": mermaid_code, "c_code": c_code})
    if not matches:
        pattern2 = r'```mermaid\s*\n(.*?)\n```'
        matches2 = re.findall(pattern2, raw_text, re.DOTALL)
        for i, code in enumerate(matches2):
            code = code.strip()
            if code:
                blocks.append({"title": f"图表{i+1}", "code": code, "c_code": ""})
    return blocks


def embed_mermaid_in_note(note_text, mermaid_blocks):
    if not mermaid_blocks:
        return note_text

    lines = note_text.split("\n")
    result_lines = []
    inserted = False

    for line in lines:
        result_lines.append(line)
        if not inserted and line.startswith("## 核心知识点详解"):
            result_lines.append("")
            result_lines.append("> **本课时知识点图表（Mermaid，自动生成）**")
            result_lines.append("> ")
            for block in mermaid_blocks:
                result_lines.append(f"> #### {block['title']}")
                result_lines.append(">")
                if block.get("c_code"):
                    result_lines.append("> ```c")
                    for c_line in block["c_code"].split("\n"):
                        result_lines.append(f"> {c_line}")
                    result_lines.append("> ```")
                    result_lines.append(">")
                result_lines.append("> ```mermaid")
                for code_line in block["code"].split("\n"):
                    result_lines.append(f"> {code_line}")
                result_lines.append("> ```")
                result_lines.append(">")
            result_lines.append("")
            inserted = True

    if not inserted:
        result_lines.append("")
        result_lines.append("## 知识点图表")
        result_lines.append("")
        for block in mermaid_blocks:
            result_lines.append(f"### {block['title']}")
            result_lines.append("")
            if block.get("c_code"):
                result_lines.append("```c")
                result_lines.append(block["c_code"])
                result_lines.append("```")
                result_lines.append("")
            result_lines.append("```mermaid")
            result_lines.append(block["code"])
            result_lines.append("```")
            result_lines.append("")

    return "\n".join(result_lines)


def strip_existing_diagrams(note_text):
    in_mermaid_block = False
    in_c_block = False
    in_diagram_section = False
    in_blockquote_diagram = False
    in_blockquote_c = False
    result = []
    lines = note_text.split("\n")

    i = 0
    while i < len(lines):
        stripped = lines[i].strip()

        if stripped.startswith("> **本课时知识点图表（Mermaid"):
            in_blockquote_diagram = True
            i += 1
            continue

        if in_blockquote_diagram:
            if stripped.startswith("> ```c") or stripped.startswith(">```c"):
                in_blockquote_c = True
                i += 1
                continue
            if in_blockquote_c:
                if stripped.startswith("> ```") or stripped == ">```":
                    in_blockquote_c = False
                i += 1
                continue
            if stripped.startswith("> ```mermaid") or stripped.startswith(">```mermaid"):
                in_mermaid_block = True
                i += 1
                continue
            if in_mermaid_block:
                if stripped.startswith("> ```") or stripped == ">```":
                    in_mermaid_block = False
                i += 1
                continue
            if stripped.startswith(">") or stripped == "":
                i += 1
                continue
            else:
                in_blockquote_diagram = False

        if not in_blockquote_diagram:
            if stripped.startswith("```mermaid") and not in_c_block:
                in_mermaid_block = True
                i += 1
                continue

            if in_mermaid_block:
                if stripped.startswith("```"):
                    in_mermaid_block = False
                i += 1
                continue

            if stripped.startswith("```c") and in_diagram_section:
                in_c_block = True
                i += 1
                continue

            if in_c_block:
                if stripped.startswith("```"):
                    in_c_block = False
                i += 1
                continue

            if stripped.startswith("## 知识点图表"):
                in_diagram_section = True
                i += 1
                continue

            if in_diagram_section:
                if stripped.startswith("### ") or stripped == "" or stripped.startswith("```"):
                    i += 1
                    continue
                else:
                    in_diagram_section = False

        if not in_mermaid_block and not in_diagram_section and not in_blockquote_diagram and not in_c_block and not in_blockquote_c:
            result.append(lines[i])
        i += 1

    while result and result[-1].strip() == "":
        result.pop()
    return "\n".join(result)


def validate_and_fix_mermaid(code):
    fixes = []
    lines = code.split("\n")
    fixed_lines = []

    for line in lines:
        original = line
        fixed = line

        fixed = re.sub(r'[（]', '(', fixed)
        fixed = re.sub(r'[）]', ')', fixed)
        if fixed != original:
            fixes.append("中文括号→英文括号")
            original = fixed

        fixed = re.sub(r'[：]', ':', fixed)
        if fixed != original:
            fixes.append("中文冒号→英文冒号")
            original = fixed

        fixed = re.sub(r'[；]', ';', fixed)
        if fixed != original:
            fixes.append("中文分号→英文分号")
            original = fixed

        fixed = re.sub(r'[，]', ',', fixed)
        if fixed != original:
            fixes.append("中文逗号→英文逗号")
            original = fixed

        if re.search(r'subgraph\s+', fixed):
            subgraph_match = re.match(r'^(\s*subgraph\s+)(.*)', fixed)
            if subgraph_match:
                prefix = subgraph_match.group(1)
                name = subgraph_match.group(2)
                cleaned_name = re.sub(r'[()（）]', '_', name)
                cleaned_name = re.sub(r'=', '_', cleaned_name)
                cleaned_name = re.sub(r'%', 'Pct', cleaned_name)
                cleaned_name = re.sub(r'\+', 'Plus', cleaned_name)
                cleaned_name = re.sub(r'#', 'No', cleaned_name)
                cleaned_name = re.sub(r'&', 'And', cleaned_name)
                cleaned_name = re.sub(r'\*', 'Star', cleaned_name)
                cleaned_name = re.sub(r'<', '_', cleaned_name)
                cleaned_name = re.sub(r'>', '_', cleaned_name)
                cleaned_name = re.sub(r'\|', '_', cleaned_name)
                cleaned_name = re.sub(r'~', '_', cleaned_name)
                cleaned_name = re.sub(r'@', '_', cleaned_name)
                cleaned_name = re.sub(r'!', '_', cleaned_name)
                if cleaned_name != name:
                    fixed = prefix + cleaned_name
                    fixes.append("subgraph名称特殊字符→安全字符")

        if re.match(r'\s*direction\s+(LR|TD|RL|BT)', fixed.strip()):
            dir_match = re.search(r'direction\s+(LR|TD|RL|BT)', fixed)
            if dir_match:
                fixed = ""
                fixes.append("移除subgraph内direction声明")

        fixed = re.sub(r'(\w)\s+(subgraph)', r'\1\n    \2', fixed)
        if fixed != original:
            fixes.append("classDef与subgraph之间添加换行")

        if 'classDef' in fixed and 'subgraph' in fixed:
            parts = fixed.split('subgraph')
            if len(parts) == 2:
                fixed = parts[0].rstrip() + '\n    subgraph' + parts[1]
                fixes.append("classDef与subgraph分行")

        arrow_label_fixed = False
        in_arrow_context = bool(re.search(r'(-\.->|-->|==>|---)\s*\|?"', fixed))
        if in_arrow_context:
            for m in reversed(list(re.finditer(r'\|"([^"]*)"\|', fixed))):
                label_content = m.group(1)
                safe_label = label_content.replace('%', '%%').replace('=', '==')
                if safe_label != label_content:
                    fixed = fixed[:m.start()] + '|"' + safe_label + '"|' + fixed[m.end():]
                    fixes.append("箭头标签特殊字符转义")
                    arrow_label_fixed = True
            if not arrow_label_fixed:
                for m in reversed(list(re.finditer(r'--"([^"]*)"-->', fixed))):
                    label_content = m.group(1)
                    safe_label = label_content.replace('%', '%%').replace('=', '==')
                    if safe_label != label_content:
                        fixed = fixed[:m.start()] + '--"' + safe_label + '"-->' + fixed[m.end():]
                        fixes.append("箭头标签特殊字符转义")
                        arrow_label_fixed = True
            if not arrow_label_fixed:
                for m in reversed(list(re.finditer(r'=="([^"]*) "==>', fixed))):
                    label_content = m.group(1)
                    safe_label = label_content.replace('%', '%%').replace('=', '==')
                    if safe_label != label_content:
                        fixed = fixed[:m.start()] + '=="' + safe_label + '"==>' + fixed[m.end():]
                        fixes.append("箭头标签特殊字符转义")
                        arrow_label_fixed = True

        fixed_lines.append(fixed)

    result = "\n".join(fixed_lines)

    result = re.sub(r'}\s*end', '} end', result)

    result = re.sub(r'classDef\s+(\w+)\s+fill:#([0-9a-fA-F]{3,8})\b',
                    r'classDef \1 fill:#\2', result)

    has_classdef = any('classDef' in l for l in fixed_lines)
    has_apply = any(':::' in l for l in fixed_lines)
    if has_apply and not has_classdef:
        header = fixed_lines[0] if fixed_lines else ""
        if header.strip().startswith(('flowchart', 'graph')):
            classdefs = (
                "    classDef data fill:#fff,stroke:#165DFF,stroke-width:2px,color:#165DFF\n"
                "    classDef active fill:#FF7D00,stroke:#FF7D00,stroke-width:3px,color:#fff\n"
                "    classDef new fill:#00B42A,stroke:#00B42A,stroke-width:2px,color:#fff\n"
                "    classDef del fill:#fff,stroke:#F53F3F,stroke-width:2px,stroke-dasharray:5 5,color:#F53F3F\n"
                "    classDef mem fill:#722ED1,stroke:#722ED1,stroke-width:2px,color:#fff\n"
                "    classDef null fill:#86909C,stroke:#86909C,stroke-width:1px,color:#fff\n"
            )
            result = header + "\n" + classdefs + "\n".join(fixed_lines[1:])
            fixes.append("补全缺失的classDef定义")

    return result, fixes


def generate_diagrams_for_notes(note_text, client, model, note_path=None):
    raw = extract_mermaid_diagrams(note_text, client, model)
    if not raw:
        print("[Mermaid图表] AI未返回内容")
        return []

    blocks = parse_mermaid_blocks(raw)
    if not blocks:
        print("[Mermaid图表] 未解析到有效的Mermaid代码块")
        return []

    for block in blocks:
        fixed_code, fixes = validate_and_fix_mermaid(block["code"])
        if fixes:
            unique_fixes = list(dict.fromkeys(fixes))
            print(f"[Mermaid图表] 修复 {block['title']}: {', '.join(unique_fixes)}")
        block["code"] = fixed_code
        print(f"[Mermaid图表] OK {block['title']}")

    return blocks


def regenerate_diagrams_for_file(md_path, client, model):
    if not os.path.exists(md_path):
        raise FileNotFoundError(f"笔记文件不存在: {md_path}")

    with open(md_path, "r", encoding="utf-8") as f:
        note_text = f.read()

    clean_note = strip_existing_diagrams(note_text)

    blocks = generate_diagrams_for_notes(clean_note, client, model, note_path=md_path)

    if blocks:
        updated_note = embed_mermaid_in_note(clean_note, blocks)
        updated_note = updated_note.encode("utf-8", errors="surrogatepass").decode("utf-8", errors="replace")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(updated_note)

    return blocks
