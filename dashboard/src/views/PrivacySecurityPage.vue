<script setup lang="ts">
import { reactive } from 'vue';
import {
  getPrivacyGuardSettings,
  savePrivacyGuardSettings,
  type PrivacyGuardSettings
} from '@/security/privacyGuard';

const settings = reactive<PrivacyGuardSettings>(getPrivacyGuardSettings());
const saved = reactive({ value: false });

function save() {
  savePrivacyGuardSettings(settings);
  saved.value = true;
  window.setTimeout(() => { saved.value = false; }, 2200);
}
</script>

<template>
  <v-container max-width="900" class="py-8">
    <div class="d-flex align-center mb-6">
      <v-avatar color="primary" variant="tonal" class="mr-4">
        <v-icon>mdi-shield-lock-outline</v-icon>
      </v-avatar>
      <div>
        <h1 class="text-h4 font-weight-bold">Privacy & Security</h1>
        <p class="text-body-1 text-medium-emphasis mt-1">Control how Persbot handles uploaded files and possible sensitive information.</p>
      </div>
    </div>

    <v-alert type="info" variant="tonal" class="mb-5">
      Persbot checks common patterns such as phone numbers, email addresses, ID numbers, bank cards, and API keys before an upload is sent to a model or plugin.
    </v-alert>

    <v-card variant="outlined">
      <v-card-title>Upload privacy guard</v-card-title>
      <v-card-text>
        <v-switch v-model="settings.enabled" color="primary" label="Show a privacy check before uploads" hide-details />
        <v-select
          v-model="settings.mode"
          class="mt-5"
          label="Risk handling"
          variant="outlined"
          :items="[
            { title: 'Warn and let me decide', value: 'warn' },
            { title: 'Block detected risks by default', value: 'block' }
          ]"
          :disabled="!settings.enabled"
        />
        <p class="text-body-2 text-medium-emphasis mt-2">
          Images are checked locally for personal details, addresses, medical fields, barcodes and QR codes. Detected codes are covered in full. Review the preview for missed details. Block mode prevents uploading the original when a match is found.
        </p>
      </v-card-text>
      <v-card-actions class="px-4 pb-4">
        <v-btn color="primary" @click="save">Save security settings</v-btn>
        <v-chip v-if="saved.value" color="success" variant="tonal">Saved</v-chip>
      </v-card-actions>
    </v-card>
  </v-container>
</template>
