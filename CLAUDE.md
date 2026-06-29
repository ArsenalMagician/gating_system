\# 浇注系统设计软件 - 项目上下文



\## 技术栈

\- Python 3.10 + conda env `pyocc`

\- pythonocc-core 7.8.1（必须使用 OCC.Core 子包导入风格）

\- PySide6 做 UI



\## 编码规范

\- 导入示例：`from OCC.Core.BRepPrimAPI import BRepPrimAPI\_MakeBox`

\- 几何精度：BRep\_Builder tolerance 设为 0.01（应对细长特征）

\- 布尔运算优先使用 BRepAlgoAPI\_Fuse / Cut



\## 业务规则

\- 浇道比：铸铁 1:2:1

\- 内浇口厚度：4-6mm

