import axios from 'axios';

export interface InstalledRecommendation {
  id: string;
  name: string;
  description: string;
  kind: string;
  source: string;
  available: boolean;
  repo: string;
  commands: { command: string; description: string }[];
}

export async function readPluginState(repo: string, name: string): Promise<InstalledRecommendation | null> {
  const { data } = await axios.get('/api/recommendation/plugin-state', { params: { repo, name } });
  if (data.status !== 'ok') throw new Error(data.message || '无法读取插件状态');
  return data.data?.source === 'installed' && typeof data.data.id === 'string'
    ? data.data as InstalledRecommendation
    : null;
}

interface SavedRecommendation {
  candidates?: { id: string; source: string; name: string; repo?: string }[];
  candidate_pool?: { installed: number; marketplace: number };
}

export async function refreshRecommendedPluginStates(
  recommendations: SavedRecommendation[],
  isCurrent: () => boolean
): Promise<void> {
  const lookups = new Map<string, {
    repo: string;
    name: string;
    entries: { recommendation: SavedRecommendation; candidate: NonNullable<SavedRecommendation['candidates']>[number] }[];
  }>();
  for (const recommendation of recommendations) {
    for (const candidate of recommendation.candidates || []) {
      if (candidate.source !== 'marketplace') continue;
      const repo = candidate.repo?.trim() || '';
      const key = JSON.stringify([repo, candidate.name]);
      let lookup = lookups.get(key);
      if (!lookup) {
        lookup = { repo, name: candidate.name, entries: [] };
        lookups.set(key, lookup);
      }
      lookup.entries.push({ recommendation, candidate });
    }
  }

  await Promise.allSettled([...lookups.values()].map(async ({ repo, name, entries }) => {
    const installed = await readPluginState(repo, name);
    if (!installed || !isCurrent()) return;
    const updatedPools = new Set<SavedRecommendation>();
    for (const { recommendation, candidate } of entries) {
      if (candidate.source !== 'marketplace') continue;
      Object.assign(candidate, installed);
      if (recommendation.candidate_pool && !updatedPools.has(recommendation)) {
        recommendation.candidate_pool.installed += 1;
        recommendation.candidate_pool.marketplace = Math.max(0, recommendation.candidate_pool.marketplace - 1);
        updatedPools.add(recommendation);
      }
    }
  }));
}

export async function installRecommendedPlugin(candidate: { repo?: string; name: string }): Promise<InstalledRecommendation> {
  const repo = candidate.repo?.trim();
  if (!repo) throw new Error('该插件没有安装地址，请在插件市场中查看。');

  const existing = await readPluginState(repo, candidate.name);
  if (existing) return existing;

  const proxy = localStorage.getItem('githubProxyRadioValue') === '1'
    ? localStorage.getItem('selectedGitHubProxy') || ''
    : '';
  const { data } = await axios.post('/api/plugin/install', { url: repo, proxy });
  if (data.status !== 'ok') {
    const installed = await readPluginState(repo, candidate.name);
    if (installed) return installed;
    throw new Error(data.message || '安装失败，请重试。');
  }

  const installed = await readPluginState(repo, data.data?.name || candidate.name);
  if (!installed) throw new Error('安装请求已完成，但插件尚未注册。请到插件管理中查看加载状态。');
  return installed;
}
