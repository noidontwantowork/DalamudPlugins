我的所有插件可以通过这个卫月第三方仓库链接来使用：

https://raw.githubusercontent.com/noidontwantowork/DalamudPlugins/main/pluginmaster.json

## 自动同步

`.github/workflows/sync-pluginmaster.yml` 每小时整点（北京时间）检查上游 `pluginmaster.json`：`.github/pluginmaster-sync.json` 中每条规则登记的插件条目只要有任一键或值变化，就把上游条目原样写入本仓库的 `pluginmaster.json` 并自动提交推送。也可以手动触发 `Sync pluginmaster` workflow。

以后要同步其他插件，只需在 `.github/pluginmaster-sync.json` 的 `rules` 里追加一条规则：

```json
{
  "id": "plugin-id",
  "upstream": "https://raw.githubusercontent.com/<owner>/<repo>/main/pluginmaster.json",
  "match": { "Name": "插件名称" },
  "ignoreFields": ["DownloadCount"]
}
```

`ignoreFields` 可选，用于在同步时从条目中剔除指定字段（不写入本地 `pluginmaster.json`）。当前 `Slappy & Grabby 国服版` 的同步规则剔除了 `DownloadCount`：Dalamud 插件安装器只在 `DownloadCount > 0` 时显示下载次数，字段缺失时按 0 处理，因此不会显示该插件的下载次数。
