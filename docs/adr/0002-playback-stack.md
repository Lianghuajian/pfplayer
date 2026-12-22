# 采用 C++20、Qt 6、QML、libmpv 和 CMake

Windows 首发，同时考虑 macOS 和 Linux。用 C++20 共享播放控制逻辑，Qt 6 和 QML 实现界面，libmpv 负责播放，CMake 管理构建。复用成熟播放引擎可减少解码和音画同步的开发工作，各平台仍需分别验证渲染和打包。
