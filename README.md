# LeetCode Coach

本地运行的 Python 网页刷题助手。它围绕用户原代码生成“最小修改”建议，而不是
直接替换成一份完全不同的标准答案。

## 功能

- Markdown 题库浏览与搜索
- 每道题独立的代码、运行结果和 AI 分析缓存
- Python 语法高亮、关键词/内置函数补全
- 独立进程限时运行 Python 代码
- 时间/空间复杂度和逐行贡献分析
- 红色删除、绿色新增的最小修改 Diff
- DeepSeek API、代理、账户名称和本地端口网页设置
- 不配置 AI 时自动使用本地 AST 分析器

## 运行要求

- Windows 10/11 或 macOS
- Python 3.10+
- 不需要安装第三方 Python 包

Windows 双击 `启动网页版.bat`，或运行：

```powershell
python run_web.py
```

启动后浏览器会自动打开。右上角“设置”可填写个人 DeepSeek API Key、代理和
本地端口。密钥仅保存在本机 `user_data/settings.json`，该目录已被 Git 忽略。

## 添加题库

出于版权和许可证考虑，本仓库不附带第三方题面。将有权使用的 Markdown 文件放入
`problems/`，文件名采用：

```text
0001.两数之和.md
```

应用启动时会自动扫描。你也可以自行取得
[代码随想录 leetcode-master](https://github.com/youngyangyang04/leetcode-master)
的内容，但复制、修改或再分发前请遵守其作者的转载要求并自行确认授权。

## AI 配置

推荐在网页“设置”中填写。默认示例位于
`config/deepseek.example.json`，真实设置不会写入该文件。

发送给模型的提示词模板位于 `prompts/minimal_optimization.txt`。调用 DeepSeek
表示用户自行接受其开放平台服务条款，题目和代码会被发送至用户配置的 API 地址。

## 安全说明

代码运行使用独立进程、隔离模式和 3 秒超时，但它不是强安全沙箱。只应执行自己
编写或信任的代码，不要将本工具作为运行陌生代码的公共服务。

## License

本项目代码采用 [MIT License](LICENSE)。第三方说明见
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
