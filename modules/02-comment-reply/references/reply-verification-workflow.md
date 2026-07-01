# 回复验证工作流

## 验证步骤

### 1. 页面提示验证
回复发送后，检查页面是否显示绿色"回复成功"提示：

```javascript
const body = await page.evaluate(() => document.body.innerText);
if (body.includes('回复成功')) {
  console.log('✅ 页面显示回复成功');
} else {
  console.log('⚠️ 未确认回复状态');
}
```

### 2. 截图验证
回复后必须截图保存，用于人工确认：

```javascript
await page.screenshot({ path: '~/douyin_reply_verify.png' });
console.log('截图已保存: ~/douyin_reply_verify.png');
```

### 3. 数据库验证
检查数据库中 reply_count 是否更新：

```bash
sqlite3 data/douyin-creator.db "SELECT reply_count FROM comments WHERE username='目标用户名';"
```

预期结果：reply_count 从 0 变为 1

### 4. 页面内容验证
检查回复内容是否显示在目标评论下方：

```javascript
const body = await page.evaluate(() => document.body.innerText);
if (body.includes('回复内容关键词')) {
  console.log('✅ 回复内容可见');
} else {
  console.log('⚠️ 回复内容未找到，可能需要滚动或展开');
}
```

### 5. 展开回复验证
如果回复被折叠，需要点击"查看X条回复"展开：

```javascript
// 点击展开回复
const expandResult = await page.evaluate(() => {
  const all = Array.from(document.querySelectorAll('*'));
  for (let i = 0; i < all.length; i++) {
    const t = all[i].innerText || '';
    if (t.includes('查看') && t.includes('条回复') && t.length < 50) {
      all[i].click();
      return 'clicked: ' + t;
    }
  }
  return 'not found';
});
```

## 常见验证失败情况

### 情况1：回复发到了错误位置
**症状：** 页面显示"回复成功"，但回复不在目标评论下方
**原因：** 点击了错误的回复按钮或发送按钮
**解决：** 用 manual-reply.mjs 的精确逻辑（从文本节点向上遍历）

### 情况2：回复被折叠
**症状：** 回复内容不可见，但有"查看X条回复"按钮
**原因：** 抖音默认折叠回复
**解决：** 点击展开按钮，或用 vision_analyze 截图确认

### 情况3：回复发送失败
**症状：** 页面显示"参数不合法"或其他错误
**原因：** 回复内容过长或包含特殊字符
**解决：** 精简回复内容，避免特殊字符

### 情况4：数据库未更新
**症状：** reply_count 仍为 0
**原因：** 脚本未正确更新数据库
**解决：** 手动更新 `UPDATE comments SET reply_count=1 WHERE username='目标用户名';`
