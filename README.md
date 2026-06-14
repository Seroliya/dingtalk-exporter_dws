- 本工具需要下载dws库，并进行登录
```
npm install -g dingtalk-workspace-cli
dws auth login
```

- 接下来，你需要获得user id或chat id

如果需要提取单聊，可获取 user id，请在终端运行
```
dws contact user search --query "姓名"
```
返回的 "userId" 字段即为纯数字 ID。


如果需要提取群聊，可获取chat id (openConversationId)，请在终端运行
```
dws chat search --query "群名称关键词"
```
返回的 "openConversationId" 字段为一串字母。

- 之后把获得的id导入配置，就可以运行啦
- 导出的格式为csv