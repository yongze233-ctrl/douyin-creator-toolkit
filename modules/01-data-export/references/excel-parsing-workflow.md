# Excel 数据解析工作流

## Node.js 解析 Excel

### 安装依赖
```bash
cd /c/Users/yongze/AppData/Local/Temp/tzfilm/auto-reply && npm install xlsx
```

### 解析单个视频数据
```javascript
const XLSX = require('xlsx');
const fs = require('fs');
const path = require('path');

const filePath = path.join(process.env.USERPROFILE, 'Downloads', 'videos_detail.xlsx');
const workbook = XLSX.readFile(filePath);
const worksheet = workbook.Sheets[workbook.SheetNames[0]];
const data = XLSX.utils.sheet_to_json(worksheet);

// 数据结构
// [
//   {
//     "视频名称": "标题",
//     "发布时间": "2026-04-11 21:24",
//     "播放量": "1607",
//     "5s完播率": "0.1903",
//     "2s跳出率": "0.4720",
//     "平均播放时长": "3.5795"
//   },
//   ...
// ]

// 注意：播放量是字符串，需要转换为数字
data.forEach(row => {
  row.播放量 = parseInt(row.播放量) || 0;
  row['5s完播率'] = parseFloat(row['5s完播率']) || 0;
  row['2s跳出率'] = parseFloat(row['2s跳出率']) || 0;
  row['平均播放时长'] = parseFloat(row['平均播放时长']) || 0;
});
```

### 解析汇总数据
```javascript
const summaryPath = path.join(process.env.USERPROFILE, 'Downloads', 'data.xlsx');
const summaryWorkbook = XLSX.readFile(summaryPath);
const summaryData = XLSX.utils.sheet_to_json(summaryWorkbook.Sheets[summaryWorkbook.SheetNames[0]]);

// 数据结构
// [
//   {
//     "发布时间": "2026-03-23 ~ 2026-06-21",
//     "体裁": "",
//     "垂类": "",
//     "周期内投稿量": "8",
//     "条均点击率": "6.97%",
//     "条均5s完播率": "27.97%",
//     "条均2s跳出率": "43.81%",
//     "条均播放时长": "5.99秒",
//     "播放量中位数": "2678",
//     "条均点赞数": "84",
//     "条均评论量": "20",
//     "条均分享量": "11"
//   }
// ]
```

## Python 解析 Excel（备用）

### 安装依赖
```bash
pip install openpyxl
```

### 解析代码
```python
import openpyxl
import json

wb = openpyxl.load_workbook('videos_detail.xlsx')
ws = wb.active

# 获取表头
headers = [cell.value for cell in ws[1]]

# 获取数据
data = []
for row in ws.iter_rows(min_row=2, values_only=True):
    row_dict = dict(zip(headers, row))
    data.append(row_dict)

print(json.dumps(data, ensure_ascii=False, indent=2))
```

## 数据合并

单个视频数据 + 页面抓取数据（点赞/评论/收藏）合并：

```javascript
// 假设 videos_detail.xlsx 有播放量数据
// 假设 pageData 有点赞/评论/收藏数据（从页面抓取）

const mergedData = videosDetail.map((video, i) => ({
  ...video,
  点赞: pageData[i]?.likes || 0,
  评论: pageData[i]?.comments || 0,
  收藏: pageData[i]?.saves || 0,
}));
```

## 数据清洗

### 播放量处理
```javascript
// "3万" → 30000
// "2.1万" → 21000
// "1607" → 1607
function parsePlayCount(str) {
  if (str.includes('万')) {
    return parseFloat(str) * 10000;
  }
  return parseInt(str) || 0;
}
```

### 百分比处理
```javascript
// "0.1903" → 19.03%
// "6.97%" → 6.97%
function parsePercent(str) {
  const num = parseFloat(str);
  if (num < 1) {
    return (num * 100).toFixed(2) + '%';
  }
  return str;
}
```
