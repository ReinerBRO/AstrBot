<template>
    <v-card class="chat-page-card" elevation="0" rounded="0">
        <v-card-text class="chat-page-container">
            <!-- 遮罩层 (手机端) -->
            <div class="mobile-overlay" v-if="isMobile && mobileMenuOpen" @click="closeMobileSidebar"></div>

            <div class="chat-layout">
                <ConversationSidebar
                    :sessions="sessions"
                    :selectedSessions="selectedSessions"
                    :currSessionId="currSessionId"
                    :selectedProjectId="selectedProjectId"
                    :transportMode="transportMode"
                    :sendShortcut="sendShortcut"
                    :isDark="isDark"
                    :chatboxMode="chatboxMode"
                    :isMobile="isMobile"
                    :mobileMenuOpen="mobileMenuOpen"
                    :projects="projects"
                    @newChat="handleNewChat"
                    @selectConversation="handleSelectConversation"
                    @editTitle="showEditTitleDialog"
                    @deleteConversation="handleDeleteConversation"
                    @batchDeleteConversations="handleBatchDeleteConversations"
                    @closeMobileSidebar="closeMobileSidebar"
                    @toggleTheme="toggleTheme"
                    @toggleFullscreen="toggleFullscreen"
                    @selectProject="handleSelectProject"
                    @createProject="showCreateProjectDialog"
                    @editProject="showEditProjectDialog"
                    @deleteProject="handleDeleteProject"
                    @updateTransportMode="setTransportMode"
                    @updateSendShortcut="setSendShortcut"
                />

                <!-- 右侧聊天内容区域 -->
                <div class="chat-content-panel">
                    <!-- Live Mode -->
                    <LiveMode v-if="liveModeOpen" @close="closeLiveMode" />

                    <!-- 正常聊天界面 -->
                    <template v-else>

                        <div v-if="currentSessionProject && messages && messages.length > 0" class="breadcrumb-container">
                            <div class="breadcrumb-content">
                                <span class="breadcrumb-emoji">{{ currentSessionProject.emoji || '📁' }}</span>
                                <span class="breadcrumb-project" @click="handleSelectProject(currentSessionProject.project_id)">{{ currentSessionProject.title }}</span>
                                <v-icon size="small" class="breadcrumb-separator">mdi-chevron-right</v-icon>
                                <span class="breadcrumb-session">{{ getCurrentSession?.display_name || tm('conversation.newConversation') }}</span>
                            </div>
                        </div>

                        <div class="message-list-wrapper" v-if="currSessionId && !selectedProjectId">
                            <MessageList :messages="messages" :isDark="isDark"
                                :isStreaming="isStreaming || isConvRunning" 
                                :isLoadingMessages="isLoadingMessages"
                                @openImagePreview="openImagePreview"
                                @replyMessage="handleReplyMessage"
                                @replyWithText="handleReplyWithText"
                                @openRefs="handleOpenRefs"
                                @recommendationFeedback="handleRecommendationFeedback"
                                ref="messageList" />
                            <div class="message-list-fade" :class="{ 'fade-dark': isDark }"></div>
                        </div>
                        <ProjectView 
                            v-else-if="selectedProjectId"
                            :project="currentProject"
                            :sessions="projectSessions"
                            @selectSession="(sessionId) => handleSelectConversation([sessionId])"
                            @editSessionTitle="showEditTitleDialog"
                            @deleteSession="handleDeleteConversation"
                        >
                            <ChatInput
                                v-model:prompt="prompt"
                                :stagedImagesUrl="stagedImagesUrl"
                                :stagedAudioUrl="stagedAudioUrl"
                                :stagedFiles="stagedNonImageFiles"
                                :disabled="false"
                                :is-running="isStreaming || isConvRunning"
                                :enableStreaming="enableStreaming"
                                :isRecording="isRecording"
                                :session-id="currSessionId || null"
                                :current-session="getCurrentSession"
                                :replyTo="replyTo"
                                :send-shortcut="sendShortcut"
                                @send="handleSendMessage"
                                @stop="handleStopMessage"
                                @toggleStreaming="toggleStreaming"
                                @removeImage="removeImage"
                                @removeAudio="removeAudio"
                                @removeFile="removeFile"
                                @startRecording="handleStartRecording"
                                @stopRecording="handleStopRecording"
                            @pasteImage="handlePaste"
                            @fileSelect="handleFileSelect"
                            @clearReply="clearReply"
                            @openLiveMode="openLiveMode"
                            ref="chatInputRef"
                        />
                        </ProjectView>
                        <WelcomeView 
                            v-else
                            :isLoading="isLoadingMessages"
                        >
                            <ChatInput
                                v-model:prompt="prompt"
                                :stagedImagesUrl="stagedImagesUrl"
                                :stagedAudioUrl="stagedAudioUrl"
                                :stagedFiles="stagedNonImageFiles"
                                :disabled="false"
                                :is-running="isStreaming || isConvRunning"
                                :enableStreaming="enableStreaming"
                                :isRecording="isRecording"
                                :session-id="currSessionId || null"
                                :current-session="getCurrentSession"
                                :replyTo="replyTo"
                                :send-shortcut="sendShortcut"
                                @send="handleSendMessage"
                                @stop="handleStopMessage"
                                @toggleStreaming="toggleStreaming"
                                @removeImage="removeImage"
                                @removeAudio="removeAudio"
                                @removeFile="removeFile"
                                @startRecording="handleStartRecording"
                                @stopRecording="handleStopRecording"
                                @pasteImage="handlePaste"
                                @fileSelect="handleFileSelect"
                                @clearReply="clearReply"
                                @openLiveMode="openLiveMode"
                                ref="chatInputRef"
                            />
                        </WelcomeView>

                        <div v-if="currSessionId && !selectedProjectId && liveRecommendation" class="live-recommendation">
                            <v-expansion-panels>
                                <v-expansion-panel>
                                    <v-expansion-panel-title>
                                        发现 {{ liveRecommendation.candidates.length }} 个可能相关的能力 · 点击查看
                                    </v-expansion-panel-title>
                                    <v-expansion-panel-text>
                                        <RecommendationCard :recommendation="liveRecommendation" @feedback="handleRecommendationFeedback" />
                                    </v-expansion-panel-text>
                                </v-expansion-panel>
                            </v-expansion-panels>
                        </div>

                        <!-- 输入区域 -->
                        <ChatInput
                            v-if="currSessionId && !selectedProjectId"
                            v-model:prompt="prompt"
                            :stagedImagesUrl="stagedImagesUrl"
                            :stagedAudioUrl="stagedAudioUrl"
                            :stagedFiles="stagedNonImageFiles"
                            :disabled="false"
                            :is-running="isStreaming || isConvRunning"
                            :enableStreaming="enableStreaming"
                            :isRecording="isRecording"
                            :session-id="currSessionId || null"
                            :current-session="getCurrentSession"
                            :replyTo="replyTo"
                            :send-shortcut="sendShortcut"
                            @send="handleSendMessage"
                            @stop="handleStopMessage"
                            @toggleStreaming="toggleStreaming"
                            @removeImage="removeImage"
                            @removeAudio="removeAudio"
                            @removeFile="removeFile"
                            @startRecording="handleStartRecording"
                            @stopRecording="handleStopRecording"
                            @pasteImage="handlePaste"
                            @fileSelect="handleFileSelect"
                            @clearReply="clearReply"
                            @openLiveMode="openLiveMode"
                            ref="chatInputRef"
                        />
                    </template>
                </div>

                <!-- Refs Sidebar -->
                <RefsSidebar v-model="refsSidebarOpen" :refs="refsSidebarRefs" />
            </div>
        </v-card-text>
    </v-card>
    
    <!-- 编辑对话标题对话框 -->
    <v-dialog v-model="editTitleDialog" max-width="400">
        <v-card>
            <v-card-title class="dialog-title">{{ tm('actions.editTitle') }}</v-card-title>
            <v-card-text>
                <v-text-field v-model="editingTitle" :label="tm('conversation.newConversation')" variant="outlined"
                    hide-details class="mt-2" @keyup.enter="handleSaveTitle" autofocus />
            </v-card-text>
            <v-card-actions>
                <v-spacer></v-spacer>
                <v-btn variant="text" @click="editTitleDialog = false" color="grey-darken-1">{{ t('core.common.cancel') }}</v-btn>
                <v-btn variant="text" @click="handleSaveTitle" color="primary">{{ t('core.common.save') }}</v-btn>
            </v-card-actions>
        </v-card>
    </v-dialog>

    <!-- 图片预览对话框 -->
    <v-dialog v-model="imagePreviewDialog" max-width="90vw" max-height="90vh">
        <v-card class="image-preview-card" elevation="8">
            <v-card-title class="d-flex justify-space-between align-center pa-4">
                <span>{{ t('core.common.imagePreview') }}</span>
                <v-btn icon="mdi-close" variant="text" @click="imagePreviewDialog = false" />
            </v-card-title>
            <v-card-text class="text-center pa-4">
                <img :src="previewImageUrl" class="preview-image-large" />
            </v-card-text>
        </v-card>
    </v-dialog>

    <!-- 创建/编辑项目对话框 -->
    <ProjectDialog
        v-model="projectDialog"
        :project="editingProject"
        @save="handleSaveProject"
    />
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue';
import { useRouter, useRoute } from 'vue-router';
import { useCustomizerStore } from '@/stores/customizer';
import { useI18n, useModuleI18n } from '@/i18n/composables';
import { useTheme } from 'vuetify';
import MessageList from '@/components/chat/MessageList.vue';
import RecommendationCard from '@/components/chat/RecommendationCard.vue';
import { installRecommendedPlugin, type InstalledRecommendation } from '@/utils/recommendationInstall';
import ConversationSidebar from '@/components/chat/ConversationSidebar.vue';
import ChatInput from '@/components/chat/ChatInput.vue';
import ProjectDialog from '@/components/chat/ProjectDialog.vue';
import ProjectView from '@/components/chat/ProjectView.vue';
import WelcomeView from '@/components/chat/WelcomeView.vue';
import RefsSidebar from '@/components/chat/message_list_comps/RefsSidebar.vue';
import LiveMode from '@/components/chat/LiveMode.vue';
import type { ProjectFormData } from '@/components/chat/ProjectDialog.vue';
import { useSessions } from '@/composables/useSessions';
import { useMessages, type Message } from '@/composables/useMessages';
import { useMediaHandling } from '@/composables/useMediaHandling';
import { useProjects } from '@/composables/useProjects';
import type { Project } from '@/components/chat/ProjectList.vue';
import { useRecording } from '@/composables/useRecording';
import { useToast } from '@/utils/toast';
import axios from 'axios';

interface Props {
    chatboxMode?: boolean;
}
type SendShortcut = 'enter' | 'shift_enter';
const SEND_SHORTCUT_STORAGE_KEY = 'chat_send_shortcut';

const props = withDefaults(defineProps<Props>(), {
    chatboxMode: false
});

const router = useRouter();
const route = useRoute();
const { t } = useI18n();
const { tm } = useModuleI18n('features/chat');
const { warning: toastWarning, success: toastSuccess, info: toastInfo } = useToast();
const theme = useTheme();
const customizer = useCustomizerStore();

// UI 状态
const isMobile = ref(false);
const mobileMenuOpen = ref(false);
const imagePreviewDialog = ref(false);
const previewImageUrl = ref('');
const isLoadingMessages = ref(false);
const liveModeOpen = ref(false);

// 使用 composables
const {
    sessions,
    selectedSessions,
    currSessionId,
    pendingSessionId,
    editTitleDialog,
    editingTitle,
    editingSessionId,
    getCurrentSession,
    getSessions,
    newSession,
    deleteSession: deleteSessionFn,
    batchDeleteSessions,
    showEditTitleDialog,
    saveTitle,
    updateSessionTitle,
    newChat
} = useSessions(props.chatboxMode);

const {
    stagedImagesUrl,
    stagedAudioUrl,
    stagedFiles,
    stagedNonImageFiles,
    getMediaFile,
    processAndUploadImage,
    processAndUploadFile,
    handlePaste,
    removeImage,
    removeAudio,
    removeFile,
    clearStaged,
    cleanupMediaCache
} = useMediaHandling();

const { isRecording: isRecording, startRecording: startRec, stopRecording: stopRec } = useRecording();

const {
    projects,
    selectedProjectId,
    getProjects,
    createProject,
    updateProject,
    deleteProject,
    addSessionToProject,
    getProjectSessions
} = useProjects();

const {
    messages,
    isStreaming,
    isConvRunning,
    enableStreaming,
    transportMode,
    currentSessionProject,
    getSessionMessages: getSessionMsg,
    sendMessage: sendMsg,
    stopMessage: stopMsg,
    toggleStreaming,
    setTransportMode,
    cleanupTransport
} = useMessages(currSessionId, getMediaFile, updateSessionTitle, getSessions);

// 组件引用
const messageList = ref<InstanceType<typeof MessageList> | null>(null);
const chatInputRef = ref<InstanceType<typeof ChatInput> | null>(null);

// 输入状态
const prompt = ref('');
const liveRecommendation = ref<any | null>(null);
watch(currSessionId, () => { liveRecommendation.value = null; });

// 项目状态
const projectDialog = ref(false);
const editingProject = ref<Project | null>(null);
const projectSessions = ref<any[]>([]);
const currentProject = computed(() =>
    projects.value.find(p => p.project_id === selectedProjectId.value)
);

// 引用消息状态
interface ReplyInfo {
    messageId: number;  // PlatformSessionHistoryMessage 的 id
    selectedText?: string;  // 选中的文本内容（可选）
}
const replyTo = ref<ReplyInfo | null>(null);

const isDark = computed(() => useCustomizerStore().uiTheme === 'PersbotDarkTheme');
const sendShortcut = ref<SendShortcut>('shift_enter');

function setSendShortcut(mode: SendShortcut) {
    sendShortcut.value = mode;
    localStorage.setItem(SEND_SHORTCUT_STORAGE_KEY, mode);
}

function focusChatInput() {
    nextTick(() => {
        chatInputRef.value?.focusInput?.();
    });
}

// 检测是否为手机端
function checkMobile() {
    isMobile.value = window.innerWidth <= 768;
    if (!isMobile.value) {
        mobileMenuOpen.value = false;
        customizer.SET_CHAT_SIDEBAR(false);
    }
}

function toggleMobileSidebar() {
    mobileMenuOpen.value = !mobileMenuOpen.value;
    customizer.SET_CHAT_SIDEBAR(mobileMenuOpen.value);
}

function closeMobileSidebar() {
    mobileMenuOpen.value = false;
    customizer.SET_CHAT_SIDEBAR(false);
}

// 同步 nav header 中的 sidebar toggle
watch(() => customizer.chatSidebarOpen, (val) => {
    if (isMobile.value) {
        mobileMenuOpen.value = val;
    }
});

function toggleTheme() {
    const newTheme = customizer.uiTheme === 'PersbotLightTheme' ? 'PersbotDarkTheme' : 'PersbotLightTheme';
    customizer.SET_UI_THEME(newTheme);
    theme.global.name.value = newTheme;
}

function toggleFullscreen() {
    if (props.chatboxMode) {
        router.push(currSessionId.value ? `/chat/${currSessionId.value}` : '/chat');
    } else {
        router.push(currSessionId.value ? `/chatbox/${currSessionId.value}` : '/chatbox');
    }
}

function openImagePreview(imageUrl: string) {
    previewImageUrl.value = imageUrl;
    imagePreviewDialog.value = true;
}

async function handleSaveTitle() {
    await saveTitle();

    // 如果在项目视图中，刷新项目会话列表
    if (selectedProjectId.value) {
        const sessions = await getProjectSessions(selectedProjectId.value);
        projectSessions.value = sessions;
    }
}

function handleReplyMessage(msg: any, index: number) {
    // 从消息中获取 id (PlatformSessionHistoryMessage 的 id)
    const messageId = msg.id;
    if (!messageId) {
        console.warn('Message does not have an id');
        return;
    }

    // 获取消息内容用于显示
    let messageContent = '';
    if (typeof msg.content.message === 'string') {
        messageContent = msg.content.message;
    } else if (Array.isArray(msg.content.message)) {
        // 从消息段数组中提取纯文本
        const textParts = msg.content.message
            .filter((part: any) => part.type === 'plain' && part.text)
            .map((part: any) => part.text);
        messageContent = textParts.join('');
    }

    // 截断过长的内容
    if (messageContent.length > 100) {
        messageContent = messageContent.substring(0, 100) + '...';
    }

    replyTo.value = {
        messageId,
        selectedText: messageContent || '[媒体内容]'
    };
}

function clearReply() {
    replyTo.value = null;
}

function handleReplyWithText(replyData: any) {
    // 处理选中文本的引用
    const { messageId, selectedText, messageIndex } = replyData;

    if (!messageId) {
        console.warn('Message does not have an id');
        return;
    }

    replyTo.value = {
        messageId,
        selectedText: selectedText  // 保存原始的选中文本
    };
}

// Refs Sidebar 状态
const refsSidebarOpen = ref(false);
const refsSidebarRefs = ref<any>(null);

function handleOpenRefs(refs: any) {
    // 如果sidebar已打开且点击的是同一个refs，则关闭
    if (refsSidebarOpen.value && refsSidebarRefs.value === refs) {
        refsSidebarOpen.value = false;
    } else {
        // 否则打开sidebar并更新refs
        refsSidebarRefs.value = refs;
        refsSidebarOpen.value = true;
    }
}

async function handleSelectConversation(sessionIds: string[]) {
    if (!sessionIds[0]) return;

    // 退出项目视图
    selectedProjectId.value = null;
    projectSessions.value = [];

    // 立即更新选中状态，避免需要点击两次
    currSessionId.value = sessionIds[0];
    selectedSessions.value = [sessionIds[0]];

    // 更新 URL
    const basePath = props.chatboxMode ? '/chatbox' : '/chat';
    if (route.path !== `${basePath}/${sessionIds[0]}`) {
        router.push(`${basePath}/${sessionIds[0]}`);
    }

    // 手机端关闭侧边栏
    if (isMobile.value) {
        closeMobileSidebar();
    }

    // 清除引用状态
    clearReply();

    // 开始加载消息
    isLoadingMessages.value = true;

    try {
        await getSessionMsg(sessionIds[0]);
    } finally {
        isLoadingMessages.value = false;
    }

    nextTick(() => {
        messageList.value?.scrollToBottom();
    });
    focusChatInput();
}

function handleNewChat() {
    newChat(closeMobileSidebar);
    messages.value = [];
    clearReply();
    // 退出项目视图
    selectedProjectId.value = null;
    projectSessions.value = [];
    focusChatInput();
}

async function handleDeleteConversation(sessionId: string) {
    await deleteSessionFn(sessionId);
    messages.value = [];

    // 如果在项目视图中，刷新项目会话列表
    if (selectedProjectId.value) {
        const sessions = await getProjectSessions(selectedProjectId.value);
        projectSessions.value = sessions;
    }
}

async function handleBatchDeleteConversations(sessionIds: string[]) {
    try {
        const result = await batchDeleteSessions(sessionIds);

        // 仅在当前会话成功删除时清除信息
        if (result.currentSessionDeleted) {
            messages.value = [];
        }

        // 失败处理
        if (result.failed_count > 0) {
            toastWarning(
                tm('batch.partialFailure', { failed: result.failed_count, total: sessionIds.length })
            );
        }

        // 如果在项目视图中，刷新项目会话列表
        if (selectedProjectId.value) {
            const sessions = await getProjectSessions(selectedProjectId.value);
            projectSessions.value = sessions;
        }
    } catch (err) {
        console.error('Batch delete sessions failed:', err);
        toastWarning(tm('batch.requestFailed'));
    }
}

async function handleSelectProject(projectId: string) {
    selectedProjectId.value = projectId;
    const sessions = await getProjectSessions(projectId);
    projectSessions.value = sessions;
    messages.value = [];

    // 清空当前会话ID，准备在项目中创建新对话
    currSessionId.value = '';
    selectedSessions.value = [];

    // 手机端关闭侧边栏
    if (isMobile.value) {
        closeMobileSidebar();
    }
}

function showCreateProjectDialog() {
    editingProject.value = null;
    projectDialog.value = true;
}

function showEditProjectDialog(project: Project) {
    editingProject.value = project;
    projectDialog.value = true;
}

async function handleSaveProject(formData: ProjectFormData, projectId?: string) {
    if (projectId) {
        await updateProject(
            projectId,
            formData.title,
            formData.emoji,
            formData.description
        );
    } else {
        await createProject(
            formData.title,
            formData.emoji,
            formData.description
        );
    }
}

async function handleDeleteProject(projectId: string) {
    await deleteProject(projectId);
}

async function handleStartRecording() {
    await startRec();
}

async function handleStopRecording() {
    const audioFilename = await stopRec();
    stagedAudioUrl.value = audioFilename;
}

async function handleFileSelect(files: FileList) {
    const imageTypes = ['image/jpeg', 'image/png', 'image/gif', 'image/webp'];
    // 将 FileList 转换为数组，避免异步处理时 FileList 被清空
    const fileArray = Array.from(files);
    for (let i = 0; i < fileArray.length; i++) {
        const file = fileArray[i];
        if (imageTypes.includes(file.type)) {
            await processAndUploadImage(file);
        } else {
            await processAndUploadFile(file);
        }
    }
}

function openLiveMode() {
    liveModeOpen.value = true;
}

function closeLiveMode() {
    liveModeOpen.value = false;
}

let lastAutoRecommendationAt = 0;
let lastAutoRecommendationSession = '';
let recommendationRevision = 0;

function shouldAutoRecommend(text: string) {
    if (text.trim().length < 6 || text.startsWith('/')) return false;
    return currSessionId.value !== lastAutoRecommendationSession || Date.now() - lastAutoRecommendationAt >= 120_000;
}

function recommendationContext() {
    return messages.value
        .filter(message => message.content.type === 'user')
        .slice(-6)
        .map(message => {
            const parts = Array.isArray(message.content.message) ? message.content.message : [];
            const text = parts
                .filter(part => part.type === 'plain' && part.text)
                .map(part => part.text)
                .join(' ')
                .trim();
            return text ? `User: ${text}` : '';
        })
        .filter(Boolean)
        .join('\n')
        .slice(-1600);
}

async function appendRecommendation(query: string, automatic = false, revision = recommendationRevision, originalMessage?: string) {
    const sessionId = currSessionId.value;
    const { data } = await axios.post('/api/recommendation/query', {
        session_id: sessionId,
        query,
        context: recommendationContext(),
        persist: !automatic,
        message: originalMessage
    });
    if (data.status !== 'ok') throw new Error(data.message || 'Recommendation failed');
    if (currSessionId.value !== sessionId || revision !== recommendationRevision) return;
    if (automatic) {
        data.data.candidates = data.data.candidates.filter((candidate: { query_match?: boolean }) => candidate.query_match);
        if (!data.data.candidates.length) return;
        liveRecommendation.value = data.data;
        return;
    }
    const { history_records: historyRecords, ...recommendation } = data.data;
    const alreadyVisible = messages.value.some(message =>
        message.content.recommendation?.recommendation_id === recommendation.recommendation_id);
    if (!alreadyVisible) {
        messages.value.push({
            id: historyRecords?.recommendation?.id,
            content: { type: 'recommendation', message: [], recommendation },
            created_at: historyRecords?.recommendation?.created_at || new Date().toISOString()
        });
    }
    return historyRecords;
}

async function handleSendMessage() {
    // 只有引用不能发送，必须有输入内容
    if (!prompt.value.trim() && stagedFiles.value.length === 0 && !stagedAudioUrl.value) {
        return;
    }
    const revision = ++recommendationRevision;
    liveRecommendation.value = null;

    const isCreatingNewSession = !currSessionId.value;
    const currentProjectId = selectedProjectId.value; // 保存当前项目ID

    if (isCreatingNewSession) {
        await newSession();

        // 如果在项目视图中创建新会话，立即退出项目视图
        if (currentProjectId) {
            selectedProjectId.value = null;
            projectSessions.value = [];
        }
    }

    const originatingSessionId = currSessionId.value;
    const promptToSend = prompt.value.trim();
    const audioNameToSend = stagedAudioUrl.value;
    const filesToSend = stagedFiles.value.map(f => ({
        attachment_id: f.attachment_id,
        url: f.url,
        original_name: f.original_name,
        type: f.type
    }));
    const replyToSend = replyTo.value ? { ...replyTo.value } : null;

    // 清空输入和附件和引用
    prompt.value = '';
    clearStaged();
    clearReply();

    if (/^\/(?:recommend|推荐)(?:\s|$)/i.test(promptToSend)) {
        const recommendationQuery = promptToSend.replace(/^\/(?:recommend|推荐)\s*/i, '') || 'Recommend the next best capability for this conversation.';
        const requestMessage = reactive<Message>({
            content: { type: 'user', message: [{ type: 'plain', text: promptToSend }] },
            created_at: new Date().toISOString()
        });
        messages.value.push(requestMessage);
        try {
            const historyRecords = await appendRecommendation(recommendationQuery, false, revision, promptToSend);
            if (historyRecords?.user) Object.assign(requestMessage, historyRecords.user);
        } catch (error) {
            toastWarning('Recommendation could not be generated.');
            console.error('Recommendation query failed:', error);
        }
        nextTick(() => messageList.value?.scrollToBottom());
        return;
    }

    // 获取选择的提供商和模型
    const selection = chatInputRef.value?.getCurrentSelection();
    const selectedProviderId = selection?.providerId || '';
    const selectedModelName = selection?.modelName || '';

    // 点击发送后立即将消息区滚到底部，确保用户看到最新消息
    nextTick(() => {
        messageList.value?.scrollToBottom();
    });

    const sendPromise = sendMsg(
        promptToSend,
        filesToSend,
        audioNameToSend,
        selectedProviderId,
        selectedModelName,
        replyToSend
    );

    if (currSessionId.value === originatingSessionId && revision === recommendationRevision && shouldAutoRecommend(promptToSend)) {
        lastAutoRecommendationAt = Date.now();
        lastAutoRecommendationSession = currSessionId.value;
        void appendRecommendation(promptToSend, true, revision).catch(error => {
            console.debug('Automatic recommendation skipped:', error);
        });
    }
    await sendPromise;

    // 发送流程结束后再兜底一次，处理异步渲染场景
    nextTick(() => {
        messageList.value?.scrollToBottom();
    });

    // 如果在项目中创建了新会话，将其添加到项目
    if (isCreatingNewSession && currentProjectId && currSessionId.value) {
        await addSessionToProject(currSessionId.value, currentProjectId);
        // 刷新会话列表，移除已添加到项目的会话
        await getSessions();
        // 重新获取会话消息以更新项目信息（用于面包屑显示）
        await getSessionMsg(currSessionId.value);
    }
}

function updateInstalledRecommendation(candidateId: string, installed: InstalledRecommendation) {
    const recommendations = [
        liveRecommendation.value,
        ...messages.value.filter(message => message.content.type === 'recommendation')
            .map(message => message.content.recommendation)
    ];
    for (const recommendation of recommendations) {
        if (!recommendation?.candidates) continue;
        const matches = recommendation.candidates.filter((candidate: { id: string }) =>
            candidate.id === candidateId || candidate.id === installed.id);
        const wasMarketplace = matches.some((candidate: { source: string }) => candidate.source === 'marketplace');
        matches.forEach((candidate: object) => Object.assign(candidate, installed));
        if (wasMarketplace && recommendation.candidate_pool) {
            recommendation.candidate_pool.installed += 1;
            recommendation.candidate_pool.marketplace = Math.max(0, recommendation.candidate_pool.marketplace - 1);
        }
    }
}

async function handleRecommendationFeedback(payload: {
    recommendationId: string;
    candidateId: string;
    action: 'used' | 'install' | 'dismissed';
    candidate: { name: string; repo?: string };
    selectedCommand?: string;
    complete: (success: boolean, message?: string) => void;
}) {
    const originatingSessionId = currSessionId.value;
    if (payload.action === 'used') {
        prompt.value = payload.selectedCommand
            ? `${payload.selectedCommand} `
            : `请使用「${payload.candidate.name}」处理我刚才的需求：`;
        focusChatInput();
    } else if (payload.action === 'install') {
        try {
            const installed = await installRecommendedPlugin(payload.candidate);
            updateInstalledRecommendation(payload.candidateId, installed);
            Object.assign(payload.candidate, installed);
            payload.complete(true);
            toastSuccess(installed.available
                ? installed.commands.length ? '插件已安装，可选择真实指令使用。' : '插件已安装，未注册聊天指令，可在插件管理中查看用法。'
                : '插件已安装，当前处于停用状态，可在插件管理中启用。');
        } catch (error) {
            const message = axios.isAxiosError(error)
                ? error.response?.data?.message || error.message
                : error instanceof Error ? error.message : '安装失败，请重试。';
            payload.complete(false, message);
            toastWarning(message);
            return;
        }
    }
    try {
        const { data } = await axios.post('/api/recommendation/feedback', {
            session_id: originatingSessionId,
            recommendation_id: payload.recommendationId,
            candidate_id: payload.candidateId,
            action: payload.action
        });
        if (data.status !== 'ok') throw new Error(data.message || 'Recommendation feedback failed');
        payload.complete(true);
        if (payload.action === 'used') {
            toastSuccess(payload.selectedCommand
                ? `已填入真实指令 ${payload.selectedCommand}，发送即可执行。`
                : `已填入使用 ${payload.candidate.name} 的请求，可编辑后发送。`);
        } else if (payload.action === 'install') {
            return;
        } else {
            toastInfo(`已降低 ${payload.candidate.name} 的后续推荐权重。`);
        }
    } catch (error) {
        payload.complete(payload.action === 'install');
        toastWarning(payload.action === 'dismissed'
            ? '未能保存不感兴趣的反馈。'
            : payload.action === 'install' ? '插件已安装，但推荐反馈未保存。' : '指令已填入，但推荐反馈未保存。');
        console.error('Recommendation feedback failed:', error);
    }
}

async function handleStopMessage() {
    await stopMsg();
}

// 路由变化监听
watch(
    () => route.path,
    (to, from) => {
        if (from &&
            ((from.startsWith('/chat') && to.startsWith('/chatbox')) ||
                (from.startsWith('/chatbox') && to.startsWith('/chat')))) {
            return;
        }

        if (to.startsWith('/chat/') || to.startsWith('/chatbox/')) {
            const pathSessionId = to.split('/')[2];
            if (pathSessionId && pathSessionId !== currSessionId.value) {
                if (sessions.value.length > 0) {
                    const session = sessions.value.find(s => s.session_id === pathSessionId);
                    if (session) {
                        handleSelectConversation([pathSessionId]);
                    }
                } else {
                    pendingSessionId.value = pathSessionId;
                }
            }
        }
    },
    { immediate: true }
);

// 会话列表加载后处理待定会话
watch(sessions, (newSessions) => {
    if (pendingSessionId.value && newSessions.length > 0) {
        const session = newSessions.find(s => s.session_id === pendingSessionId.value);
        if (session) {
            selectedSessions.value = [pendingSessionId.value];
            handleSelectConversation([pendingSessionId.value]);
            pendingSessionId.value = null;
        }
    } else if (!currSessionId.value && newSessions.length > 0) {
        const firstSession = newSessions[0];
        selectedSessions.value = [firstSession.session_id];
        handleSelectConversation([firstSession.session_id]);
    }
});

onMounted(() => {
    const storedShortcut = localStorage.getItem(SEND_SHORTCUT_STORAGE_KEY);
    if (storedShortcut === 'enter' || storedShortcut === 'shift_enter') {
        sendShortcut.value = storedShortcut;
    }
    checkMobile();
    window.addEventListener('resize', checkMobile);
    getSessions();
    getProjects();
});

onBeforeUnmount(() => {
    window.removeEventListener('resize', checkMobile);
    cleanupMediaCache();
    cleanupTransport();
});
</script>

<style scoped>
/* 基础动画 */
@keyframes fadeIn {
    from {
        opacity: 0;
        transform: translateY(10px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

.chat-page-card {
    width: 100%;
    height: 100%;
    max-height: 100%;
    overflow: hidden;
    overscroll-behavior: none;
}

.chat-page-container {
    width: 100%;
    height: 100%;
    max-height: 100%;
    padding: 0;
    overflow: hidden;
}

.chat-layout {
    height: 100%;
    max-height: 100%;
    display: flex;
    overflow: hidden;
}

/* 手机端遮罩层 */
.mobile-overlay {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background-color: rgba(0, 0, 0, 0.5);
    z-index: 999;
    animation: fadeIn 0.3s ease;
}

.chat-content-panel {
    height: 100%;
    max-height: 100%;
    width: 100%;
    display: flex;
    flex-direction: column;
    overflow: hidden;
}

.live-recommendation {
    width: min(760px, calc(100% - 32px));
    max-height: 40%;
    overflow-y: auto;
    margin: 0 auto 8px;
    flex-shrink: 0;
}

.message-list-wrapper {
    flex: 1;
    position: relative;
    overflow: hidden;
    display: flex;
    flex-direction: column;
}

.message-list-fade {
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    height: 40px;
    background: linear-gradient(to top, rgba(255, 255, 255, 1) 0%, rgba(255, 255, 255, 0) 100%);
    pointer-events: none;
    z-index: 1;
}

.message-list-fade.fade-dark {
    background: linear-gradient(to top, rgba(30, 30, 30, 1) 0%, rgba(30, 30, 30, 0) 100%);
}

.conversation-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px;
    padding-left: 16px;
    border-bottom: 1px solid var(--v-theme-border);
    width: 100%;
    padding-right: 32px;
    flex-shrink: 0;
}

.mobile-menu-btn {
    margin-right: 8px;
}

.conversation-header-actions {
    display: flex;
    gap: 8px;
    align-items: center;
}

.fullscreen-icon {
    cursor: pointer;
    margin-left: 8px;
}

.breadcrumb-container {
    padding: 8px 16px;
    border-bottom: 1px solid var(--v-theme-border);
    flex-shrink: 0;
}

.breadcrumb-content {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 14px;
}

.breadcrumb-emoji {
    font-size: 16px;
}

.breadcrumb-project {
    font-weight: 500;
    cursor: pointer;
    transition: opacity 0.2s;
}

.breadcrumb-project:hover {
    opacity: 0.7;
}

.breadcrumb-separator {
    opacity: 0.5;
}

.breadcrumb-session {
    opacity: 0.7;
}

.fade-in {
    animation: fadeIn 0.3s ease-in-out;
}

.dialog-title {
    font-size: 18px;
    font-weight: 500;
    padding-bottom: 8px;
}

/* 手机端样式调整 */
@media (max-width: 768px) {
    .chat-content-panel {
        width: 100%;
    }

    .chat-page-container {
        padding: 0 !important;
    }

    .conversation-header {
        padding: 2px;
    }
}
</style>
