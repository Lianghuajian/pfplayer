# 字幕预览与任务隔离
Status: ready-for-agent

- 预览写入只更新本任务新建的文件，保留已有视频、字幕及相邻临时文件。
- 切换视频后，旧任务的进度、字幕和失败信息不得出现在新视频界面。
- 验证命令 .venv\Scripts\python.exe -m unittest test_subtitle_safety
