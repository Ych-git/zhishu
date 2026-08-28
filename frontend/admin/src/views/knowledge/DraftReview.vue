<template>
  <div class="review-page">
    <aside class="candidate-pane">
      <div class="pane-header"><div><h2>知识候选审核</h2><span>{{ total }} 条待处理</span></div><el-button :icon="Refresh" circle :loading="loading" @click="loadCandidates" /></div>
      <div class="candidate-tabs"><button class="active">待审核 ({{ total }})</button></div>
      <div v-loading="loading" class="candidate-list">
        <button v-for="item in candidates" :key="item.id" type="button" class="candidate-item" :class="{active:selected?.id===item.id}" @click="selectCandidate(item)">
          <div class="candidate-meta"><el-tag size="small" :type="item.proposal_type === 'merge' ? 'warning' : 'info'">{{ proposalLabel(item.proposal_type) }}</el-tag><time>{{ formatTime(item.created_at) }}</time></div>
          <strong>{{ item.title }}</strong><p>{{ contentPreview(item.content) }}</p><div class="candidate-foot"><span>来源工单 #{{ item.source_ticket_id.slice(0,8) }}</span><span>置信度 {{ Math.round(item.confidence * 100) }}%</span></div>
        </button>
        <div v-if="!candidates.length && !loading" class="candidate-empty"><el-icon><CircleCheck /></el-icon><strong>没有待审核候选</strong><span>已完成工单生成的候选会出现在这里</span></div>
      </div>
      <el-pagination v-if="total > size" v-model:current-page="page" small :page-size="size" :total="total" layout="prev, pager, next" @current-change="loadCandidates" />
    </aside>

    <main class="review-workspace">
      <template v-if="selected">
        <div class="workspace-header"><div><span>审核工作区</span><strong>{{ form.title || selected.title }}</strong></div><div><el-button type="danger" plain @click="reject">驳回</el-button><el-button type="primary" :loading="saving" @click="approve">保存并批准入库</el-button></div></div>
        <div class="workspace-scroll">
          <el-alert v-if="selected.confidence < .7" title="该候选置信度较低，请重点核对故障原因和处理步骤" type="warning" :closable="false" show-icon />
          <section class="summary-box"><div class="summary-title"><el-icon><Cpu /></el-icon><strong>AI 候选摘要</strong></div><p>该内容由已完成工单自动提取。批准后才会创建或更新知识文章，并进入向量索引队列。</p><div class="summary-facts"><span>来源 #{{ selected.source_ticket_id.slice(0,8) }}</span><span>置信度 {{ Math.round(selected.confidence * 100) }}%</span><span>{{ selected.references?.length || 0 }} 条引用</span></div></section>
          <section class="editor-panel">
            <el-form label-position="top">
              <div class="form-grid"><el-form-item label="入库方式"><el-radio-group v-model="form.proposal_type"><el-radio-button value="create">新建文章</el-radio-button><el-radio-button value="merge">合并文章</el-radio-button></el-radio-group></el-form-item><el-form-item v-if="form.proposal_type === 'merge'" label="目标文章"><el-select v-model="form.target_article_id" filterable placeholder="选择要更新的文章"><el-option v-for="article in articles" :key="article.id" :label="article.title" :value="article.id" /></el-select></el-form-item><el-form-item v-else label="所属分类"><el-select v-model="form.category_id" clearable placeholder="选择分类"><el-option v-for="category in categories" :key="category.id" :label="category.name" :value="category.id" /></el-select></el-form-item></div>
              <el-form-item label="知识标题"><el-input v-model="form.title" maxlength="200" /></el-form-item>
              <el-form-item label="标签"><el-select v-model="form.tags" multiple filterable allow-create default-first-option placeholder="输入后回车添加标签" style="width:100%" /></el-form-item>
              <el-form-item label="正文内容（Markdown）"><div class="content-editor"><el-radio-group v-model="mode" size="small"><el-radio-button value="edit">编辑</el-radio-button><el-radio-button value="preview">预览</el-radio-button></el-radio-group><el-input v-if="mode==='edit'" v-model="form.content" type="textarea" :rows="20" /><div v-else class="markdown-preview" v-html="renderMarkdown(form.content)" /></div></el-form-item>
            </el-form>
          </section>
          <section v-if="selected.references?.length" class="reference-panel"><h3>引用来源</h3><div class="reference-grid"><article v-for="(reference,index) in selected.references" :key="index"><el-icon><Document /></el-icon><div><strong>{{ reference.title || reference.type || `引用 ${index+1}` }}</strong><span>{{ reference.id || reference.article_id || '知识检索来源' }}</span></div></article></div></section>
        </div>
      </template>
      <div v-else class="workspace-empty"><el-icon><Document /></el-icon><strong>选择一条知识候选开始审核</strong><span>审核内容、分类、标签和引用来源后再批准入库</span></div>
    </main>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { CircleCheck, Cpu, Document, Refresh } from '@element-plus/icons-vue'
import { marked } from 'marked'
import { adminKnowledgeApi } from '@/api/knowledge'
import httpClient from '@/api/client'

const candidates = ref<any[]>([]); const categories = ref<any[]>([]); const articles = ref<any[]>([]); const selected = ref<any>(null); const loading = ref(false); const saving = ref(false); const page = ref(1); const size = 20; const total = ref(0); const mode = ref('edit')
const form = reactive({ proposal_type: 'create' as 'create'|'merge', target_article_id: '', title: '', content: '', category_id: '', tags: [] as string[] })
const proposalLabel = (value:string) => ({ create:'建议新建', merge:'建议合并', review:'待判断', skip:'建议跳过' }[value] || value)
const formatTime = (value?:string) => value ? value.replace('T',' ').slice(5,16) : '-'
const contentPreview = (value?:string) => (value || '').replace(/[#*`>\n]/g,' ').replace(/\s+/g,' ').trim().slice(0,100)
const renderMarkdown = (value:string) => marked(value || '', { breaks:true }) as string
onMounted(async () => { await Promise.all([loadCandidates(), loadOptions()]) })
async function loadCandidates() { loading.value = true; try { const r = await adminKnowledgeApi.listCandidates({ page:page.value, size }); candidates.value = r.data?.rows || []; total.value = r.data?.total || 0; if (selected.value) { const fresh = candidates.value.find(item=>item.id===selected.value.id); if (fresh) selectCandidate(fresh); else selected.value = null } else if (candidates.value.length) selectCandidate(candidates.value[0]) } finally { loading.value=false } }
async function loadOptions() { const [categoryResult, articleResult] = await Promise.allSettled([httpClient.get('/categories'), httpClient.get('/admin/knowledge',{params:{page:1,size:100,status:1}})]); if(categoryResult.status==='fulfilled') categories.value=categoryResult.value.data||[]; if(articleResult.status==='fulfilled') articles.value=articleResult.value.data?.rows||[] }
function selectCandidate(item:any) { selected.value=item; form.proposal_type=item.proposal_type==='merge'?'merge':'create'; form.target_article_id=item.target_article_id||''; form.title=item.title||''; form.content=item.content||''; form.category_id=''; form.tags=Array.isArray(item.tags)?[...item.tags]:[]; mode.value='edit' }
async function approve() { if(!selected.value || !form.title.trim() || !form.content.trim()) { ElMessage.warning('标题和正文不能为空'); return } if(form.proposal_type==='merge' && !form.target_article_id) { ElMessage.warning('请选择要合并的目标文章'); return } try { await ElMessageBox.confirm('批准后将创建索引任务，确认继续？','批准入库',{type:'info'}) } catch { return } saving.value=true; try { await adminKnowledgeApi.approveCandidate(selected.value.id,{ proposal_type:form.proposal_type,target_article_id:form.proposal_type==='merge'?form.target_article_id:undefined,title:form.title.trim(),content:form.content,category_id:form.proposal_type==='create'?(form.category_id||undefined):undefined,tags:form.tags }); ElMessage.success('候选已批准，索引任务已提交'); selected.value=null; await loadCandidates() } finally { saving.value=false } }
async function reject() { if(!selected.value) return; let note=''; try { const result=await ElMessageBox.prompt('请填写驳回原因，便于后续追溯','驳回知识候选',{inputPattern:/\S+/,inputErrorMessage:'驳回原因不能为空',type:'warning'}); note=result.value } catch { return } await adminKnowledgeApi.rejectCandidate(selected.value.id,note); ElMessage.success('候选已驳回'); selected.value=null; await loadCandidates() }
</script>

<style scoped>
.review-page { height: calc(100vh - var(--header-height) - 48px); min-height: 680px; display:grid; grid-template-columns:360px minmax(0,1fr); overflow:hidden; border:1px solid #dbe3ee; background:#fff; }.candidate-pane { display:flex; min-width:0; flex-direction:column; border-right:1px solid #dbe3ee; }.pane-header { min-height:76px; padding:14px 18px; display:flex; align-items:center; justify-content:space-between; }.pane-header h2 { margin:0; font-size:18px; }.pane-header span { color:var(--text-secondary); font-size:12px; }.candidate-tabs { display:flex; padding:0 18px 12px; }.candidate-tabs button { flex:1; height:36px; border:1px solid #bed5f8; background:var(--color-primary-bg); color:var(--color-primary); font-weight:600; }.candidate-list { flex:1; overflow-y:auto; border-top:1px solid #e2e8f0; }.candidate-item { width:100%; padding:16px 18px; text-align:left; border:0; border-bottom:1px solid #e2e8f0; border-left:3px solid transparent; background:#fff; cursor:pointer; }.candidate-item:hover { background:#f8fafc; }.candidate-item.active { border-left-color:var(--color-primary); background:#f8fbff; }.candidate-meta,.candidate-foot { display:flex; justify-content:space-between; gap:10px; color:var(--text-secondary); font-size:11px; }.candidate-item > strong { display:block; margin:10px 0 6px; font-size:14px; }.candidate-item > p { height:40px; overflow:hidden; margin:0 0 10px; color:var(--text-secondary); font-size:12px; line-height:20px; }.candidate-empty { min-height:260px; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; }.candidate-empty .el-icon { margin-bottom:10px; color:var(--color-success); font-size:30px; }.candidate-empty span { color:var(--text-secondary); font-size:12px; }
.review-workspace { min-width:0; display:flex; flex-direction:column; overflow:hidden; background:#f8fafc; }.workspace-header { min-height:76px; padding:12px 20px; display:flex; align-items:center; justify-content:space-between; gap:16px; border-bottom:1px solid #dbe3ee; background:#fff; }.workspace-header > div:first-child { min-width:0; display:flex; flex-direction:column; }.workspace-header span { color:var(--text-secondary); font-size:11px; }.workspace-header strong { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-size:15px; }.workspace-scroll { flex:1; overflow-y:auto; padding:20px; }.summary-box,.editor-panel,.reference-panel { margin-top:16px; padding:20px; border:1px solid #dbe3ee; background:#fff; }.summary-box { margin-top:0; background:#f4f8ff; }.summary-title { display:flex; align-items:center; gap:8px; }.summary-title .el-icon { color:var(--color-primary); }.summary-box p { color:var(--text-secondary); font-size:13px; line-height:1.7; }.summary-facts { display:flex; gap:18px; color:var(--text-secondary); font-size:12px; }.form-grid { display:grid; grid-template-columns:1fr 1fr; gap:16px; }.content-editor { width:100%; }.content-editor > .el-radio-group { margin-bottom:10px; }.markdown-preview { min-height:440px; padding:16px; border:1px solid #dbe3ee; background:#fff; line-height:1.8; }.reference-panel h3 { margin:0 0 14px; font-size:15px; }.reference-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }.reference-grid article { display:flex; gap:10px; padding:13px; border:1px solid #e2e8f0; }.reference-grid article > .el-icon { color:var(--color-primary); }.reference-grid article div { min-width:0; display:flex; flex-direction:column; }.reference-grid strong { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-size:12px; }.reference-grid span { color:var(--text-secondary); font-size:11px; }.workspace-empty { flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center; }.workspace-empty .el-icon { margin-bottom:14px; color:var(--text-hint); font-size:42px; }.workspace-empty span { color:var(--text-secondary); font-size:12px; }
@media (max-width:1050px) { .review-page { grid-template-columns:300px minmax(0,1fr); }.reference-grid,.form-grid { grid-template-columns:1fr; } }
</style>
