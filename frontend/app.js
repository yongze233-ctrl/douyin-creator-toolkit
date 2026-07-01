// 抖音创作者工具包 · 前端逻辑

// ─── 全局状态 ─────────────────────────────────────────────────────────────

let currentPage = 'overview';
let commentFilter = 'all';
let statusTimeoutId = null;
let cachedData = {
    stats: null,
    trending: null,
    ideas: null,
    comments: null,
    analysis: null,
};

const pageTitles = {
    overview: '总览',
    videos: '作品数据',
    trending: '爆款采集',
    comments: '评论管理',
    ideas: 'AI 选题',
    analysis: '账号分析',
    settings: '设置',
};

// ─── UI 基础 ──────────────────────────────────────────────────────────────

function showStatus(msg, type = 'info') {
    const bar = document.getElementById('statusBar');
    const text = document.getElementById('statusText');
    const icon = document.getElementById('statusIcon');
    text.textContent = msg;
    bar.className = `status-bar ${type}`;
    icon.textContent = type === 'success' ? '✅' : type === 'error' ? '❌' : 'ℹ️';
    // 清理旧定时器，避免新消息被提前隐藏
    if (statusTimeoutId) clearTimeout(statusTimeoutId);
    statusTimeoutId = setTimeout(hideStatus, 5000);
}

function hideStatus() {
    document.getElementById('statusBar').classList.add('hidden');
}

async function fetchJSON(url, options = {}) {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 300000);
    try {
        const resp = await fetch(url, { ...options, signal: controller.signal });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        return resp.json();
    } finally {
        clearTimeout(timeoutId);
    }
}

function formatNumber(n) {
    if (n === undefined || n === null || n === '-') return '-';
    const num = Number(n);
    if (num >= 100000000) return (num / 100000000).toFixed(1) + '亿';
    if (num >= 10000) return (num / 10000).toFixed(1) + 'w';
    return num.toLocaleString();
}

function formatText(text, maxLen = 60) {
    if (!text) return '-';
    return text.length > maxLen ? text.slice(0, maxLen) + '…' : text;
}

function formatDate(ts) {
    if (!ts) return '-';
    const d = new Date(ts);
    if (isNaN(d.getTime())) return ts.slice(0, 16);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function escapeHtml(text) {
    return String(text == null ? '' : text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function SafeString(value) { this.value = value; }
SafeString.prototype.toString = function () { return this.value; };
function safe(value) { return new SafeString(value); }

function html(strings, ...values) {
    return strings.reduce((result, str, i) => {
        const v = values[i];
        if (v === undefined || v === null) return result + str;
        if (v instanceof SafeString) return result + str + v.value;
        return result + str + escapeHtml(v);
    }, '');
}

// ─── 导航 ─────────────────────────────────────────────────────────────────

function navigateTo(page) {
    if (!pageTitles[page]) return;
    currentPage = page;

    // 更新导航高亮
    document.querySelectorAll('.nav-item').forEach(el => {
        el.classList.toggle('active', el.dataset.page === page);
    });

    // 更新页面标题
    document.getElementById('pageTitle').textContent = pageTitles[page];

    // 切换页面显示
    document.querySelectorAll('.page').forEach(el => {
        el.classList.toggle('active', el.id === `page-${page}`);
    });

    // 关闭移动端侧边栏
    document.getElementById('sidebar').classList.remove('open');
    document.getElementById('sidebarOverlay').classList.remove('open');

    // 切换页面时刷新当前页数据展示
    renderCurrentPage();
}

function toggleSidebar() {
    document.getElementById('sidebar').classList.toggle('open');
    document.getElementById('sidebarOverlay').classList.toggle('open');
}

// ─── 任务执行 ─────────────────────────────────────────────────────────────

async function runTask(btn, url, name) {
    const names = {
        export: '数据导出',
        trending: '爆款采集',
        advise: 'AI 选题'
    };
    const originalText = btn ? btn.innerHTML : '';
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<span>⏳</span> 执行中...';
    }
    showStatus(`正在执行${names[name]}，请稍候...`, 'info');
    try {
        const data = await fetchJSON(url, { method: 'POST' });
        if (data.success) {
            const match = (data.stdout || '').match(/成功导入\s*(\d+)\s*条|成功采集并入库\s*(\d+)\s*条|从本地导入\s*(\d+)\s*条|共入库\s*(\d+)\s*条|已保存\s*([^\n]+)|已生成\s*(\d+)\s*条|成功回复\s*(\d+)\s*条|成功发送\s*(\d+)\s*条|已导出\s*(\d+)\s*条/);
            const detail = match ? match[0] : '';
            showStatus(`${names[name]}执行成功${detail ? '：' + detail : ''}`, 'success');
        } else {
            showStatus(`${names[name]}执行失败：${data.error || data.stderr || '未知错误'}`, 'error');
        }
        await loadAll(true);
    } catch (err) {
        showStatus(`${names[name]}请求失败：${err.message}`, 'error');
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = originalText;
        }
    }
}

// ─── 数据加载 ─────────────────────────────────────────────────────────────

async function loadAll(silent = false) {
    if (!silent) showStatus('正在加载数据...', 'info');
    try {
        const [stats, trending, ideas, comments, analysis, prompt] = await Promise.all([
            fetchJSON('/api/stats'),
            fetchJSON('/api/trending'),
            fetchJSON('/api/ideas'),
            fetchJSON('/api/comments'),
            fetchJSON('/api/analysis'),
            fetchJSON('/api/config/prompt'),
        ]);
        cachedData = { stats, trending, ideas, comments, analysis };
        if (prompt.success) {
            document.getElementById('customPrompt').value = prompt.custom_prompt || '';
        }
        renderCurrentPage();
        if (!silent) hideStatus();
    } catch (err) {
        showStatus('数据加载失败：' + err.message, 'error');
    }
}

function renderCurrentPage() {
    renderOverview();
    renderVideosPage();
    renderTrendingPage();
    renderCommentsPage();
    renderIdeasPage();
    renderAnalysisPage();
}

// ─── 总览页 ───────────────────────────────────────────────────────────────

function renderOverview() {
    const stats = cachedData.stats || {};
    const trending = cachedData.trending || {};
    const ideas = cachedData.ideas || {};
    const comments = cachedData.comments || {};
    const analysis = cachedData.analysis || {};

    document.getElementById('kpiVideos').textContent = formatNumber(stats.count || 0);
    document.getElementById('kpiPlays').textContent = formatNumber(stats.total_plays || 0);
    document.getElementById('kpiTrending').textContent = formatNumber(trending.count || 0);
    document.getElementById('kpiIdeas').textContent = formatNumber(ideas.count || 0);

    const pendingComments = (comments.comments || []).filter(c => c.reply_count === 0).length;
    document.getElementById('kpiComments').textContent = formatNumber(pendingComments);

    const hasAnalysis = analysis && analysis.analysis;
    const analysisKpi = document.getElementById('kpiAnalysis');
    const analysisMeta = document.getElementById('kpiAnalysisMeta');
    if (hasAnalysis) {
        analysisKpi.textContent = '已分析';
        analysisKpi.style.color = 'var(--success)';
        analysisMeta.textContent = (analysis.analysis.analyzed_at || '').slice(0, 16);
    } else {
        analysisKpi.textContent = '未分析';
        analysisKpi.style.color = 'var(--text-muted)';
        analysisMeta.textContent = '请先导出数据';
    }

    // 最近爆款
    const trendingList = document.getElementById('overviewTrendingList');
    const trendingVideos = (trending.videos || []).slice(0, 5);
    if (trendingVideos.length) {
        trendingList.innerHTML = trendingVideos.map(v => html`
            <div class="list-item">
                <div class="item-title" title="${v.title || ''}">${formatText(v.title, 50)}</div>
                <div class="item-meta">
                    <span>👤 ${v.author || '未知'}</span>
                    <span>❤️ ${formatNumber(v.likes)}</span>
                    <span>💬 ${formatNumber(v.comments)}</span>
                    <span>▶️ ${formatNumber(v.plays)}</span>
                </div>
                ${v.transcript ? safe(`<div class="item-desc">${escapeHtml(formatText(v.transcript, 80))}</div>`) : ''}
                ${renderTags(v.hashtags)}
            </div>
        `).join('');
    } else {
        trendingList.innerHTML = `
            <div class="empty-state">
                <div class="icon">🔥</div>
                <p>暂无爆款数据，点击上方「采集爆款」获取</p>
            </div>`;
    }

    // 待回复评论
    const commentsList = document.getElementById('overviewCommentsList');
    const pendingItems = (comments.comments || []).filter(c => c.reply_count === 0).slice(0, 5);
    if (pendingItems.length) {
        commentsList.innerHTML = pendingItems.map(c => html`
            <div class="list-item">
                <div class="item-title">${formatText(c.comment_text, 60)}</div>
                <div class="item-meta">
                    <span>👤 ${c.username || '-'}</span>
                    <span>🎬 ${formatText(c.work_title, 30)}</span>
                </div>
                ${c.reply_message ? safe(`<div class="item-desc">回复：${escapeHtml(formatText(c.reply_message, 60))}</div>`) : ''}
            </div>
        `).join('');
    } else {
        commentsList.innerHTML = `
            <div class="empty-state">
                <div class="icon">💬</div>
                <p>${(comments.comments || []).length ? '暂无待回复评论' : '暂无评论数据，进入评论管理页导出'}</p>
            </div>`;
    }

    // 最新选题
    const ideasList = document.getElementById('overviewIdeasList');
    const latestIdeas = (ideas.ideas || []).slice(0, 3);
    if (latestIdeas.length) {
        ideasList.innerHTML = latestIdeas.map(idea => html`
            <div class="list-item">
                <div class="item-title">${formatText(idea.topic, 60)}</div>
                <div class="item-meta">
                    <span class="badge badge-purple">热度 ${idea.estimated_hot_score || '-'}/10</span>
                    <span>🎯 ${idea.target_audience || ''}</span>
                </div>
                <div class="item-desc">${formatText(idea.reason, 100)}</div>
            </div>
        `).join('');
    } else {
        ideasList.innerHTML = `
            <div class="empty-state">
                <div class="icon">💡</div>
                <p>暂无选题建议，点击「AI 选题」生成</p>
            </div>`;
    }
}

// ─── 作品数据页 ───────────────────────────────────────────────────────────

function renderVideosPage() {
    const stats = cachedData.stats || {};
    const videos = stats.videos || [];

    document.getElementById('videoKpiCount').textContent = formatNumber(videos.length);
    document.getElementById('videoKpiPlays').textContent = formatNumber(stats.total_plays || 0);
    document.getElementById('videoKpiLikes').textContent = formatNumber(videos.reduce((s, v) => s + (v.likes || 0), 0));

    const avgFinish = videos.length
        ? (videos.reduce((s, v) => s + (v.finish_rate || 0), 0) / videos.length).toFixed(1) + '%'
        : '-';
    document.getElementById('videoKpiAvgFinish').textContent = avgFinish;

    const tbody = document.querySelector('#videosTable tbody');
    if (videos.length) {
        tbody.innerHTML = videos.slice(0, 50).map(v => html`
            <tr>
                <td class="title-cell" title="${v.title || ''}">${formatText(v.title, 40)}</td>
                <td>${formatNumber(v.plays)}</td>
                <td>${formatNumber(v.likes)}</td>
                <td>${formatNumber(v.comments)}</td>
                <td>${formatNumber(v.shares)}</td>
                <td>${v.finish_rate != null ? v.finish_rate + '%' : '-'}</td>
                <td>${v.ctr != null ? v.ctr + '%' : '-'}</td>
                <td>${formatDate(v.timestamp)}</td>
            </tr>
        `).join('');
    } else {
        tbody.innerHTML = '<tr><td colspan="8" class="empty-state"><p>暂无数据</p></td></tr>';
    }
}

// ─── 爆款采集页 ───────────────────────────────────────────────────────────

function renderTrendingPage() {
    const trending = cachedData.trending || {};
    const analysis = cachedData.analysis || {};
    const videos = trending.videos || [];

    // 关键词展示
    const keywordsEl = document.getElementById('trendingKeywords');
    const keywords = (analysis.analysis && analysis.analysis.top_keywords) || [];
    if (keywords.length) {
        keywordsEl.innerHTML = keywords.map(k => html`<span class="keyword-tag">${k}</span>`).join('');
    } else {
        keywordsEl.innerHTML = html`<span class="keyword-tag">未获取关键词</span>`;
    }

    const grid = document.getElementById('trendingGrid');
    if (videos.length) {
        grid.innerHTML = videos.slice(0, 30).map(v => html`
            <div class="trending-card">
                <div class="trending-cover">
                    ${v.cover_url ? safe(`<img src="${escapeHtml(v.cover_url)}" alt="" onerror="this.style.display='none'; this.parentElement.innerHTML='🎬';">`) : '🎬'}
                </div>
                <div class="trending-body">
                    <div class="trending-title" title="${v.title || ''}">${formatText(v.title, 60)}</div>
                    <div class="trending-author">👤 ${v.author || '未知作者'}</div>
                    <div class="trending-stats">
                        <span>❤️ ${formatNumber(v.likes)}</span>
                        <span>💬 ${formatNumber(v.comments)}</span>
                        <span>▶️ ${formatNumber(v.plays)}</span>
                    </div>
                    ${renderTags(v.hashtags)}
                </div>
            </div>
        `).join('');
    } else {
        grid.innerHTML = `
            <div class="empty-state full-width">
                <div class="icon">🔥</div>
                <p>暂无爆款数据，点击「开始采集」从抖音获取</p>
            </div>`;
    }
}

// ─── 评论管理页 ───────────────────────────────────────────────────────────

function getSentimentBadge(sentiment) {
    const map = {
        'praise': { class: 'badge-green', text: '表扬' },
        'question': { class: 'badge-blue', text: '提问' },
        'complain': { class: 'badge-orange', text: '吐槽' },
        'promotion': { class: 'badge-purple', text: '广告' },
        'other': { class: 'badge-gray', text: '其他' }
    };
    const s = map[sentiment] || map.other;
    return `<span class="badge ${s.class}">${s.text}</span>`;
}

function filterComments(filter) {
    commentFilter = filter;
    document.querySelectorAll('.filter-tab').forEach(el => {
        el.classList.toggle('active', el.dataset.filter === filter);
    });
    renderCommentsPage();
}

function getFilterLabel(filter) {
    const labels = { all: '全部', pending: '待回复', generated: '已生成', sent: '已发送', failed: '失败' };
    return labels[filter] || '全部';
}

function renderCommentsPage() {
    const comments = cachedData.comments || {};
    const allComments = comments.comments || [];

    const filtered = allComments.filter(c => {
        if (commentFilter === 'pending') return c.reply_count === 0 && !c.reply_message;
        if (commentFilter === 'generated') return c.reply_count === 0 && !!c.reply_message;
        if (commentFilter === 'sent') return c.reply_count > 0;
        if (commentFilter === 'failed') return c.reply_count < 0;
        return true;
    });

    const tbody = document.querySelector('#commentsTable tbody');
    if (filtered.length) {
        tbody.innerHTML = filtered.map(c => {
            let badgeClass = 'badge-orange';
            let badgeText = '待回复';
            if (c.reply_count > 0) { badgeClass = 'badge-green'; badgeText = '已回复'; }
            else if (c.reply_count < 0) { badgeClass = 'badge-red'; badgeText = '失败'; }
            else if (c.reply_message) { badgeClass = 'badge-blue'; badgeText = '已生成'; }

            const hasReply = c.reply_message && c.reply_message.trim();
            const canSend = hasReply && c.reply_count === 0;

            return html`
                <tr>
                    <td class="title-cell" title="${c.work_title || ''}">${formatText(c.work_title, 25)}</td>
                    <td>${c.username || '-'}</td>
                    <td class="title-cell" title="${c.comment_text || ''}">${formatText(c.comment_text, 35)}</td>
                    <td>${safe(getSentimentBadge(c.sentiment))}</td>
                    <td class="title-cell" title="${c.reply_message || ''}">${formatText(c.reply_message || '-', 30)}</td>
                    <td><span class="badge ${badgeClass}">${badgeText}</span></td>
                    <td>
                        ${!hasReply ? safe(`<button class="btn btn-sm" onclick="generateReply(${c.id})">✍️ 生成</button>`) : ''}
                        ${canSend ? safe(`<button class="btn btn-sm btn-primary" onclick="sendReply(${c.id})">📤 发送</button>`) : ''}
                    </td>
                </tr>
            `;
        }).join('');
    } else {
        tbody.innerHTML = '<tr><td colspan="7" class="empty-state"><p>暂无匹配评论</p></td></tr>';
    }
}

async function generateReply(commentId) {
    showStatus('正在生成回复...', 'info');
    try {
        const data = await fetchJSON(`/api/comments/generate/${commentId}`, { method: 'POST' });
        if (data.success) {
            showStatus('回复生成成功', 'success');
            await loadComments();
        } else {
            showStatus('生成失败：' + (data.error || '未知错误'), 'error');
        }
    } catch (err) {
        showStatus('请求失败：' + err.message, 'error');
    }
}

async function generateAllReplies() {
    const workTitle = prompt('请输入作品标题关键词（留空则处理全部未回复评论）：', '');
    if (workTitle === null) return;
    if (!confirm('确定要为所有未回复评论生成回复文案吗？')) return;

    showStatus('正在批量生成回复文案...', 'info');
    try {
        const data = await fetchJSON('/api/comments/generate-all', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ work_title: workTitle || '' })
        });
        if (data.success) {
            showStatus(data.message, 'success');
            await loadComments();
        } else {
            showStatus('批量生成失败：' + (data.error || '未知错误'), 'error');
        }
    } catch (err) {
        showStatus('请求失败：' + err.message, 'error');
    }
}

function togglePromptEditor() {
    const el = document.getElementById('promptEditor');
    el.style.display = el.style.display === 'none' ? 'block' : 'none';
}

async function saveCustomPrompt() {
    const promptText = document.getElementById('customPrompt').value.trim();
    showStatus('正在保存提示词...', 'info');
    try {
        const data = await fetchJSON('/api/config/prompt', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ custom_prompt: promptText })
        });
        if (data.success) {
            showStatus('提示词已保存' + (promptText ? '' : '，将使用默认提示词'), 'success');
        } else {
            showStatus('保存失败：' + (data.error || '未知错误'), 'error');
        }
    } catch (err) {
        showStatus('请求失败：' + err.message, 'error');
    }
}

function resetCustomPrompt() {
    if (confirm('确定要清空自定义提示词并恢复默认吗？')) {
        document.getElementById('customPrompt').value = '';
        saveCustomPrompt();
    }
}

async function sendReply(commentId) {
    showStatus('正在发送回复...', 'info');
    try {
        const data = await fetchJSON(`/api/comments/reply/${commentId}`, { method: 'POST' });
        if (data.success) {
            showStatus('回复发送成功', 'success');
            await loadComments();
        } else {
            showStatus('发送失败：' + (data.error || '未知错误'), 'error');
        }
    } catch (err) {
        showStatus('请求失败：' + err.message, 'error');
    }
}

async function exportComments() {
    const workTitle = prompt('请输入作品标题关键词（留空则处理全部）：', '');
    if (workTitle === null) return;

    showStatus('正在从抖音导出评论...', 'info');
    try {
        const data = await fetchJSON('/api/comments/export', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ work_title: workTitle || '' })
        });
        if (data.success) {
            showStatus(data.message, 'success');
            await loadComments();
        } else {
            showStatus('导出失败：' + (data.error || '未知错误'), 'error');
        }
    } catch (err) {
        showStatus('请求失败：' + err.message, 'error');
    }
}

async function replyAllComments() {
    const workTitle = prompt('请输入作品标题关键词（留空则处理全部）：', '');
    if (workTitle === null) return;
    if (!confirm('确定要一键回复所有未回复评论吗？这会打开浏览器并自动发送。')) return;

    showStatus('正在一键回复...', 'info');
    try {
        const data = await fetchJSON('/api/comments/reply-all', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ work_title: workTitle || '' })
        });
        if (data.success) {
            showStatus(data.message, 'success');
            await loadComments();
        } else {
            showStatus('一键回复失败：' + (data.error || '未知错误'), 'error');
        }
    } catch (err) {
        showStatus('请求失败：' + err.message, 'error');
    }
}

async function loadComments() {
    const data = await fetchJSON('/api/comments');
    cachedData.comments = data;
    renderCommentsPage();
    renderOverview();
}

// ─── AI 选题页 ────────────────────────────────────────────────────────────

function renderIdeasPage() {
    const ideas = cachedData.ideas || {};
    const list = document.getElementById('ideasList');
    const items = ideas.ideas || [];

    if (items.length) {
        list.innerHTML = items.map(idea => html`
            <div class="list-item">
                <div class="item-title">${formatText(idea.topic, 80)}</div>
                <div class="item-meta">
                    <span class="badge badge-purple">热度 ${idea.estimated_hot_score || '-'}/10</span>
                    <span>🎯 ${idea.target_audience || ''}</span>
                </div>
                <div class="item-desc">${formatText(idea.reason, 120)}</div>
                ${idea.script_outline ? safe(`<div class="script-outline">${escapeHtml(idea.script_outline).replace(/\n/g, '<br>')}</div>`) : ''}
            </div>
        `).join('');
    } else {
        list.innerHTML = `
            <div class="empty-state">
                <div class="icon">💡</div>
                <p>暂无选题建议，点击「生成选题」开始</p>
            </div>`;
    }
}

// ─── 账号分析页 ────────────────────────────────────────────────────────────

function renderAnalysisPage() {
    const analysis = cachedData.analysis || {};
    const a = analysis.analysis;

    const heroDesc = document.getElementById('analysisHeroDesc');
    const metricsEl = document.getElementById('analysisMetrics');
    const keywordsEl = document.getElementById('analysisKeywords');
    const summaryEl = document.getElementById('analysisSummary');
    const audienceEl = document.getElementById('analysisAudience');
    const pillarsEl = document.getElementById('analysisPillars');
    const suggestionsEl = document.getElementById('analysisSuggestions');
    const topVideosEl = document.getElementById('analysisTopVideos');

    const empty = '<div class="empty-state"><p>暂无数据</p></div>';

    if (!a) {
        heroDesc.textContent = '基于最新导出的视频数据，分析账号定位、内容关键词与表现趋势';
        summaryEl.textContent = '暂无分析数据，请先导出账号数据。';
        audienceEl.textContent = '暂无受众画像数据。';
        keywordsEl.innerHTML = '<span class="keyword-tag">暂无数据</span>';
        pillarsEl.innerHTML = empty;
        suggestionsEl.innerHTML = empty;
        topVideosEl.innerHTML = empty;
        return;
    }

    heroDesc.textContent = `分析于 ${(a.analyzed_at || '').slice(0, 16)} · 基于 ${a.total_videos || 0} 条视频`;

    metricsEl.innerHTML = html`
        <div class="kpi-card">
            <div class="kpi-icon blue">🎬</div>
            <div class="kpi-body"><div class="kpi-value">${a.total_videos || 0}</div><div class="kpi-label">分析视频数</div></div>
        </div>
        <div class="kpi-card">
            <div class="kpi-icon purple">▶️</div>
            <div class="kpi-body"><div class="kpi-value">${formatNumber(a.avg_plays)}</div><div class="kpi-label">平均播放</div></div>
        </div>
        <div class="kpi-card">
            <div class="kpi-icon green">📈</div>
            <div class="kpi-body"><div class="kpi-value">${a.avg_finish_rate ? a.avg_finish_rate.toFixed(1) + '%' : '-'}</div><div class="kpi-label">平均完播率</div></div>
        </div>
        <div class="kpi-card">
            <div class="kpi-icon orange">❤️</div>
            <div class="kpi-body"><div class="kpi-value">${a.avg_likes ? Math.round(a.avg_likes) : '-'}</div><div class="kpi-label">平均点赞</div></div>
        </div>
    `;

    const kws = a.top_keywords || [];
    keywordsEl.innerHTML = kws.length
        ? kws.map(kw => html`<span class="keyword-tag">${kw}</span>`).join('')
        : html`<span class="keyword-tag">暂无关键词</span>`;

    summaryEl.textContent = a.content_summary || '暂无内容总结';
    audienceEl.textContent = a.audience || '暂无受众画像数据。';

    const renderList = (items) => items.length
        ? items.map(item => html`
            <div class="list-item">
                <div class="item-desc">${item}</div>
            </div>
        `).join('')
        : empty;

    pillarsEl.innerHTML = renderList(a.content_pillars || []);
    suggestionsEl.innerHTML = renderList(a.improvement_suggestions || []);

    const topTitles = a.top_video_titles || [];
    if (topTitles.length) {
        topVideosEl.innerHTML = topTitles.map(t => html`
            <div class="list-item">
                <div class="item-title">${formatText(t, 80)}</div>
            </div>
        `).join('');
    } else {
        topVideosEl.innerHTML = empty;
    }
}

// ─── 工具函数 ─────────────────────────────────────────────────────────────

function renderTags(tags) {
    if (!Array.isArray(tags) || !tags.length) return safe('');
    const markup = `<div class="item-tags">${tags.slice(0, 8).map(t => `<span class="tag">#${escapeHtml(t)}</span>`).join('')}</div>`;
    return safe(markup);
}

async function clearAllData() {
    if (!confirm('确定要清空所有数据吗？\n这会删除本账号视频、爆款样本、选题建议、评论等所有数据，且无法恢复。')) return;

    showStatus('正在清空数据...', 'info');
    try {
        const data = await fetchJSON('/api/reset', { method: 'POST' });
        if (data.success) {
            showStatus(data.message, 'success');
            await loadAll(true);
        } else {
            showStatus('清空失败：' + (data.error || '未知错误'), 'error');
        }
    } catch (err) {
        showStatus('请求失败：' + err.message, 'error');
    }
}

// ─── 初始化 ───────────────────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
    loadAll();
});
