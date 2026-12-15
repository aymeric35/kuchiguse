<script setup lang="ts">
import { ref } from "vue";
import { useAppStore } from "../../stores/appStore";
import { useClusterStore } from "../../stores/clusterStore";
import { useI18n } from "../../shared/i18n/useI18n";
import type { Cluster } from "../../shared/types/api";

const appStore = useAppStore();
const clusterStore = useClusterStore();
const { msg, clusterTitle, clusterRule, formatSessionsCount, formatLastPracticed } = useI18n();

const showForm = ref(false);
const editingId = ref<string | null>(null);
const saving = ref(false);

const formId = ref("");
const formTitle = ref("");
const formLevel = ref("N4/N3");
const formFormsText = ref("");
const formRule = ref("");

function openCreate() {
  editingId.value = null;
  formId.value = "";
  formTitle.value = "";
  formLevel.value = "N4/N3";
  formFormsText.value = "";
  formRule.value = "";
  showForm.value = true;
  appStore.clearError();
}

function openEdit(cluster: Cluster) {
  editingId.value = cluster.id;
  formId.value = cluster.id;
  formTitle.value = cluster.title;
  formLevel.value = cluster.level;
  formFormsText.value = cluster.forms.join(", ");
  formRule.value = cluster.decision_rule;
  showForm.value = true;
  appStore.clearError();
}

function cancelForm() {
  showForm.value = false;
  editingId.value = null;
}

async function submitForm() {
  const forms = formFormsText.value
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  if (!formId.value.trim() || !formTitle.value.trim() || forms.length === 0 || !formRule.value.trim()) {
    appStore.showError("Please fill all fields (id, title, at least 1 form, and decision rule).", "Validation");
    return;
  }

  saving.value = true;
  appStore.clearError();
  try {
    const payload = {
      id: formId.value.trim().toLowerCase(),
      title: formTitle.value.trim(),
      level: formLevel.value.trim(),
      forms,
      decision_rule: formRule.value.trim(),
    };
    if (editingId.value) {
      await clusterStore.updateCluster(editingId.value, payload);
    } else {
      await clusterStore.createCluster(payload);
    }
    showForm.value = false;
    editingId.value = null;
  } catch (err) {
    appStore.showError(err instanceof Error ? err.message : String(err), "Cluster");
  } finally {
    saving.value = false;
  }
}

async function removeCluster(clusterId: string) {
  appStore.clearError();
  try {
    await clusterStore.deleteCluster(clusterId);
  } catch (err) {
    appStore.showError(err instanceof Error ? err.message : String(err), "Cluster");
  }
}
</script>

<template>
  <section class="card" aria-labelledby="clusters-manager-title">
    <div class="card-header">
      <div>
        <h2 id="clusters-manager-title">{{ msg.clustersHeading }}</h2>
        <p class="subtitle">{{ msg.clustersDesc }}</p>
      </div>
      <button type="button" class="btn btn-primary" data-testid="new-cluster-btn" @click="openCreate">
        {{ msg.newClusterBtn }}
      </button>
    </div>

    <!-- Inline Create / Edit Form -->
    <form
      v-if="showForm"
      class="cluster-form"
      data-testid="cluster-form"
      @submit.prevent="submitForm"
    >
      <h3>{{ editingId ? msg.editClusterTitle : msg.createClusterTitle }}</h3>
      <div class="form-row-2">
        <div class="field">
          <label for="cm-id">{{ msg.fieldClusterId }}</label>
          <input id="cm-id" v-model="formId" type="text" placeholder="obligation-advice" required />
        </div>
        <div class="field">
          <label for="cm-level">{{ msg.fieldClusterLevel }}</label>
          <input id="cm-level" v-model="formLevel" type="text" placeholder="N4/N3" required />
        </div>
      </div>

      <div class="field">
        <label for="cm-title">{{ msg.fieldClusterTitle }}</label>
        <input id="cm-title" v-model="formTitle" type="text" placeholder="Obligation & Advice" required />
      </div>

      <div class="field">
        <label for="cm-forms">{{ msg.fieldClusterForms }}</label>
        <input
          id="cm-forms"
          v-model="formFormsText"
          type="text"
          class="jp"
          placeholder="〜なければならない, 〜ほうがいい, 〜べきだ"
          required
        />
      </div>

      <div class="field">
        <label for="cm-rule">{{ msg.fieldClusterRule }}</label>
        <textarea id="cm-rule" v-model="formRule" required></textarea>
      </div>

      <div class="btn-row" style="justify-content: flex-end">
        <button type="button" class="btn btn-ghost" @click="cancelForm">{{ msg.cancelBtn }}</button>
        <button type="submit" class="btn btn-success" :disabled="saving" data-testid="save-cluster-btn">
          {{ msg.saveClusterBtn }}
        </button>
      </div>
    </form>

    <!-- Cluster List -->
    <div class="manage-list">
      <article v-for="c in clusterStore.clusters" :key="c.id" class="manage-item">
        <div class="manage-head">
          <div>
            <strong>{{ clusterTitle(c) }}</strong>
            <span class="badge" style="margin-left: 8px">{{ c.level }}</span>
            <span class="slug-tag">{{ c.id }}</span>
          </div>
          <div class="btn-row">
            <button type="button" class="btn btn-sm" @click="openEdit(c)">
              {{ msg.editBtn }}
            </button>
            <button
              type="button"
              class="btn btn-sm btn-ghost"
              :disabled="clusterStore.clusters.length <= 1"
              @click="removeCluster(c.id)"
            >
              {{ msg.deleteBtn }}
            </button>
          </div>
        </div>
        <div class="forms-list" style="margin: 8px 0">
          <span v-for="f in c.forms" :key="f" class="form-chip">{{ f }}</span>
        </div>
        <p class="subtitle jp">{{ clusterRule(c) }}</p>
        <div class="manage-meta">
          <span>{{ formatSessionsCount(c.sessions_count) }}</span>
          <span>{{ formatLastPracticed(c.last_practiced) }}</span>
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.cluster-form {
  background: var(--bg-elevated);
  border: 1px solid var(--accent);
  border-radius: var(--radius-sm);
  padding: 18px;
  margin-bottom: 18px;
}

.form-row-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.manage-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.manage-item {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 15px;
}

.manage-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.slug-tag {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  color: var(--text-muted);
  margin-left: 8px;
}

.manage-meta {
  display: flex;
  gap: 16px;
  font-size: 0.8rem;
  color: var(--text-muted);
  margin-top: 8px;
}

@media (max-width: 640px) {
  .form-row-2 {
    grid-template-columns: 1fr;
  }
}
</style>
