<template>
  <v-card class="recommendation-card" variant="outlined">
    <div class="recommendation-header">
      <div>
        <div class="recommendation-kicker">能力推荐</div>
        <div class="recommendation-title">可以帮你完成这项任务</div>
      </div>
      <v-chip size="small" color="primary" variant="tonal">
        {{ recommendation.intent_tags.join(' · ') || '当前对话' }}
      </v-chip>
    </div>

    <div class="recommendation-summary">
      根据当前对话，从 {{ recommendation.candidate_pool?.installed || 0 }} 个已安装插件、
      {{ recommendation.candidate_pool?.marketplace || 0 }} 个市场插件和
      {{ recommendation.candidate_pool?.skills || 0 }} 个技能中筛选。
    </div>

    <div
      v-for="candidate in recommendation.candidates"
      :key="candidate.id"
      class="candidate-row"
      :class="{ dismissed: actionStates[candidate.id] === 'dismissed' }"
    >
      <div class="candidate-topline">
        <div>
          <div class="candidate-name">{{ candidate.name }}</div>
          <div class="candidate-meta">{{ candidate.kind === 'skill' ? '技能' : '插件' }}</div>
        </div>
        <v-chip size="x-small" :color="candidate.available ? 'success' : 'warning'" variant="tonal">
          {{ statusLabel(candidate) }}
        </v-chip>
      </div>

      <p v-if="candidate.description" class="candidate-description">{{ candidate.description }}</p>
      <p v-if="candidate.explanation.intent[0]" class="recommendation-reason">
        {{ candidate.explanation.intent[0] }}
      </p>

      <div v-if="candidate.commands?.length" class="command-preview">
        <span class="command-label">已注册指令</span>
        <button
          v-for="item in candidate.commands.slice(0, 3)"
          :key="item.command"
          type="button"
          class="command-chip"
          :disabled="!candidate.available || Boolean(pendingCandidate) || actionStates[candidate.id] === 'dismissed'"
          :title="item.description || `填入 ${item.command}`"
          @click="act(candidate, 'used', item.command)"
        >{{ item.command }}</button>
        <span v-if="(candidate.commands?.length || 0) > 3">+{{ (candidate.commands?.length || 0) - 3 }}</span>
      </div>

      <v-expansion-panels flat class="evidence-panels">
        <v-expansion-panel>
          <v-expansion-panel-title>为什么推荐</v-expansion-panel-title>
          <v-expansion-panel-text>
            <div class="evidence-label">当前对话</div>
            <div v-for="item in candidate.explanation.intent" :key="item" class="evidence-item">{{ item }}</div>
            <div class="evidence-label">对话偏好</div>
            <div v-for="item in candidate.explanation.profile" :key="item" class="evidence-item">{{ item }}</div>
            <div class="evidence-label">历史反馈</div>
            <div v-for="item in candidate.explanation.feedback" :key="item" class="evidence-item">{{ item }}</div>
          </v-expansion-panel-text>
        </v-expansion-panel>
      </v-expansion-panels>

      <div class="candidate-actions">
        <v-menu v-if="candidate.available && (candidate.commands?.length || 0) > 1">
          <template #activator="{ props: menuProps }">
            <v-btn
              v-bind="menuProps"
              size="small"
              color="primary"
              variant="flat"
              :loading="pendingCandidate === candidate.id"
              :disabled="Boolean(pendingCandidate) || actionStates[candidate.id] === 'dismissed'"
            >
              选择指令
            </v-btn>
          </template>
          <v-list density="compact" class="command-menu">
            <v-list-item
              v-for="item in candidate.commands"
              :key="item.command"
              :title="item.command"
              :subtitle="item.description"
              @click="act(candidate, 'used', item.command)"
            />
          </v-list>
        </v-menu>
        <v-btn
          v-else-if="candidate.kind === 'skill'"
          size="small"
          variant="tonal"
          color="primary"
          :to="{ path: '/extension', hash: '#skills' }"
        >查看技能</v-btn>
        <v-btn
          v-else-if="candidate.source === 'installed' && (!candidate.available || !candidate.commands?.length)"
          size="small"
          variant="tonal"
          color="primary"
          :to="{ path: '/extension', hash: '#installed' }"
        >管理插件</v-btn>
        <v-btn
          v-else
          size="small"
          color="primary"
          variant="flat"
          :loading="pendingCandidate === candidate.id"
          :disabled="Boolean(pendingCandidate) || actionStates[candidate.id] === 'dismissed' || (candidate.source === 'marketplace' && !candidate.repo)"
          @click="act(candidate, candidate.source === 'marketplace' ? 'install' : 'used', candidate.commands?.[0]?.command)"
        >
          {{ candidate.source === 'marketplace' ? (installErrors[candidate.id] ? '重试安装' : '安装插件') : '填入指令' }}
        </v-btn>
        <v-btn
          v-if="candidate.source === 'marketplace' && candidate.repo"
          size="small"
          variant="text"
          :href="candidate.repo"
          target="_blank"
          rel="noopener noreferrer"
        >插件介绍</v-btn>
        <v-btn
          size="small"
          variant="text"
          :disabled="Boolean(pendingCandidate) || actionStates[candidate.id] === 'dismissed'"
          @click="act(candidate, 'dismissed')"
        >不感兴趣</v-btn>
        <span v-if="actionStates[candidate.id]" class="action-result">
          {{ actionLabel(actionStates[candidate.id]) }}
        </span>
      </div>
      <v-alert v-if="installErrors[candidate.id]" type="error" variant="tonal" density="compact" class="mt-2">
        {{ installErrors[candidate.id] }}
      </v-alert>
    </div>
  </v-card>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue';

type RecommendationAction = 'used' | 'install' | 'dismissed';

interface RecommendationCandidate {
  id: string;
  name: string;
  description?: string;
  kind: string;
  source: string;
  available: boolean;
  fit: number;
  cost: number;
  confidence: number;
  repo?: string;
  commands?: { command: string; description: string }[];
  explanation: { intent: string[]; profile: string[]; feedback: string[] };
}

const props = defineProps<{
  recommendation: {
    recommendation_id: string;
    intent_tags: string[];
    context_intent_tags?: string[];
    conversation_profile_tags?: string[];
    candidate_pool?: { marketplace: number; installed: number; skills: number };
    candidates: RecommendationCandidate[];
  };
}>();

const emit = defineEmits<{
  feedback: [payload: {
    recommendationId: string;
    candidateId: string;
    action: RecommendationAction;
    candidate: RecommendationCandidate;
    selectedCommand?: string;
    complete: (success: boolean, message?: string) => void;
  }];
}>();

const actionStates = reactive<Record<string, RecommendationAction>>({});
const pendingCandidate = ref('');
const pendingAction = ref<RecommendationAction | null>(null);
const installErrors = reactive<Record<string, string>>({});

function act(candidate: RecommendationCandidate, action: RecommendationAction, selectedCommand?: string) {
  if (pendingCandidate.value) return;
  const candidateId = candidate.id;
  delete installErrors[candidateId];
  pendingCandidate.value = candidateId;
  pendingAction.value = action;
  emit('feedback', {
    recommendationId: props.recommendation.recommendation_id,
    candidateId: candidate.id,
    action,
    candidate,
    selectedCommand,
    complete: (success: boolean, message?: string) => {
      pendingCandidate.value = '';
      pendingAction.value = null;
      if (success && action !== 'install') actionStates[candidateId] = action;
      if (!success && action === 'install') installErrors[candidateId] = message || '安装失败，请重试。';
    },
  });
}

function actionLabel(action: RecommendationAction) {
  if (action === 'used') return '已填入输入框';
  if (action === 'install') return '已安装';
  return '将降低后续推荐权重';
}

function statusLabel(candidate: RecommendationCandidate) {
  if (pendingCandidate.value === candidate.id && pendingAction.value === 'install') return '安装中';
  if (candidate.source === 'marketplace') return '未安装';
  if (!candidate.available) return '已停用';
  return candidate.kind === 'skill' ? '可使用' : '已启用';
}
</script>

<style scoped>
.recommendation-card { max-width: 760px; border-color: rgba(var(--v-theme-primary), .45); background: rgba(var(--v-theme-primary), .035); }
.recommendation-header, .candidate-topline, .candidate-actions { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.recommendation-header { padding: 18px 18px 10px; }
.recommendation-kicker { color: rgb(var(--v-theme-primary)); font-size: 11px; font-weight: 700; letter-spacing: 1px; }
.recommendation-title { font-size: 18px; font-weight: 700; }
.recommendation-summary { padding: 0 18px 14px; color: rgba(var(--v-theme-on-surface), .7); font-size: 13px; line-height: 1.5; }
.candidate-row { border-top: 1px solid rgba(var(--v-theme-on-surface), .1); padding: 14px 18px; }
.candidate-name { font-weight: 700; }
.candidate-meta { color: rgba(var(--v-theme-on-surface), .65); font-size: 12px; }
.candidate-description { margin: 8px 0; color: rgba(var(--v-theme-on-surface), .75); font-size: 13px; line-height: 1.6; }
.recommendation-reason { margin: 5px 0; color: rgb(var(--v-theme-primary)); font-size: 12px; line-height: 1.5; }
.command-preview { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; margin: 8px 0 2px; color: rgba(var(--v-theme-on-surface), .65); font-size: 11px; }
.command-label { font-weight: 700; }
.command-chip { padding: 3px 8px; border: 1px solid rgba(var(--v-theme-primary), .2); border-radius: 6px; color: rgb(var(--v-theme-primary)); background: rgba(var(--v-theme-primary), .07); font-family: monospace; cursor: pointer; }
.command-chip:hover:not(:disabled), .command-chip:focus-visible { background: rgba(var(--v-theme-primary), .16); }
.command-chip:disabled { opacity: .55; cursor: not-allowed; }
.command-menu { width: min(520px, 80vw); max-height: 360px; }
.evidence-panels { margin: 4px -8px; }
.evidence-label { margin-top: 6px; font-size: 12px; font-weight: 700; }
.evidence-item { color: rgba(var(--v-theme-on-surface), .72); font-size: 12px; line-height: 1.45; }
.candidate-actions { justify-content: flex-start; flex-wrap: wrap; margin-top: 8px; }
.candidate-row.dismissed { opacity: .55; }
.action-result { color: rgb(var(--v-theme-success)); font-size: 12px; font-weight: 600; }
</style>
