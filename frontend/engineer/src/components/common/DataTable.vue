<template>
  <div class="data-table-wrapper">
    <el-table
      v-loading="loading"
      :data="data"
      :border="border"
      :stripe="stripe"
      :highlight-current-row="highlightCurrentRow"
      :max-height="maxHeight"
      @sort-change="handleSortChange"
      style="width: 100%"
    >
      <el-table-column
        v-for="col in columns"
        :key="col.prop"
        :prop="col.prop"
        :label="col.label"
        :width="col.width"
        :min-width="col.minWidth"
        :sortable="col.sortable"
        :fixed="col.fixed"
        :align="col.align || 'left'"
        show-overflow-tooltip
      >
        <template v-if="col.formatter" #default="scope">
          {{ col.formatter(scope.row, scope.column, scope.row[col.prop], scope.$index) }}
        </template>
      </el-table-column>

      <template #empty>
        <div class="table-empty">
          <el-icon :size="40" color="#c0c4cc"><FolderOpened /></el-icon>
          <p>{{ emptyText }}</p>
        </div>
      </template>
    </el-table>

    <div v-if="showPagination && pagination" class="table-pagination">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="currentPageSize"
        :page-sizes="pageSizes"
        :total="pagination.total"
        layout="total, sizes, prev, pager, next, jumper"
        background
        @size-change="handleSizeChange"
        @current-change="handlePageChange"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { FolderOpened } from '@element-plus/icons-vue'

export interface ColumnDef {
  prop: string
  label: string
  width?: string | number
  minWidth?: string | number
  /** Render function receives (row, column, cellValue, index) */
  formatter?: (
    row: Record<string, unknown>,
    column: Record<string, unknown>,
    cellValue: unknown,
    index: number,
  ) => string
  sortable?: boolean | 'custom'
  fixed?: boolean | 'left' | 'right'
  align?: 'left' | 'center' | 'right'
}

export interface PaginationState {
  page: number
  size: number
  total: number
}

interface SortInfo {
  prop: string | null
  order: 'ascending' | 'descending' | null
}

const props = withDefaults(
  defineProps<{
    columns: ColumnDef[]
    data: Record<string, unknown>[]
    loading?: boolean
    pagination?: PaginationState | null
    /** v-model for pagination — provide this instead of pagination for two-way binding */
    showPagination?: boolean
    border?: boolean
    stripe?: boolean
    highlightCurrentRow?: boolean
    maxHeight?: string | number
    emptyText?: string
    pageSizes?: number[]
  }>(),
  {
    loading: false,
    pagination: null,
    showPagination: true,
    border: true,
    stripe: true,
    highlightCurrentRow: false,
    maxHeight: undefined,
    emptyText: '暂无数据',
    pageSizes: () => [10, 20, 50, 100],
  },
)

const emit = defineEmits<{
  (e: 'page-change', page: number): void
  (e: 'size-change', size: number): void
  (e: 'sort-change', sort: SortInfo): void
}>()

const currentPage = ref(props.pagination?.page ?? 1)
const currentPageSize = ref(props.pagination?.size ?? 10)

watch(
  () => props.pagination,
  (val) => {
    if (val) {
      currentPage.value = val.page
      currentPageSize.value = val.size
    }
  },
)

function handlePageChange(page: number) {
  emit('page-change', page)
}

function handleSizeChange(size: number) {
  emit('size-change', size)
}

function handleSortChange(sort: { prop: string | null; order: 'ascending' | 'descending' | null }) {
  emit('sort-change', {
    prop: sort.prop,
    order: sort.order,
  })
}
</script>

<style scoped>
.data-table-wrapper {
  width: 100%;
}

.table-empty {
  text-align: center;
  padding: 36px 0;
}

.table-empty p {
  margin: 8px 0 0;
  font-size: 13px;
  color: #b0b0b0;
}

.table-pagination {
  display: flex;
  justify-content: flex-end;
  padding: 16px 0 0;
}
</style>
