<script setup lang="ts">
import { computed, onMounted } from "vue";
import { useDashboardStore } from "../../stores/dashboardStore";
import { useI18n } from "../../shared/i18n/useI18n";
import JapaneseText from "../../components/JapaneseText.vue";

const dashboardStore = useDashboardStore();
const { msg, categoryLabel } = useI18n();

const summary = computed(() => dashboardStore.summary);
const maxErrorCount = computed(() => {
  const list = summary.value?.error_breakdown ?? [];
  return list.length > 0 ? Math.max(...list.map((i) => i.count)) : 1;
});

onMounted(() => {
  dashboardStore.fetchSummary();
});
</script>

<template>
  <section class="card" aria-labelledby="dashboard-title">
    <div class="card-header">
      <div>
        <h2 id="dashboard-title">{{ msg.dashboardHeading }}</h2>
        <p class="subtitle">{{ msg.dashboardDesc }}</p>
      </div>
      <button type="button" class="btn btn-ghost" @click="dashboardStore.fetchSummary()">
        {{ msg.refreshBtn }}
      </button>
    </div>

    <div v-if="summary">
      <div class="stats-grid">
        <div class="stat-tile">
          <div class="stat-label">{{ msg.statTotalSessions }}</div>
          <div class="stat-num">{{ summary.total_sessions }}</div>
        </div>
        <div class="stat-tile">
          <div class="stat-label">{{ msg.statOralWritten }}</div>
          <div class="stat-num">{{ summary.oral_sessions }} / {{ summary.written_sessions }}</div>
        </div>
        <div class="stat-tile">
          <div class="stat-label">{{ msg.statTake2Rate }}</div>
          <div class="stat-num">{{ summary.take2_completion_rate }}%</div>
        </div>
        <div class="stat-tile">
          <div class="stat-label">{{ msg.statMissions }}</div>
          <div class="stat-num">{{ summary.missions_completed }} / {{ summary.missions_total }}</div>
        </div>
      </div>

      <div class="dash-columns">
        <!-- Error Categories Breakdown -->
        <div class="dash-box">
          <h3>{{ msg.errorBreakdownTitle }}</h3>
          <p v-if="summary.error_breakdown.length === 0" class="subtitle">
            {{ msg.noHistoryYet }}
          </p>
          <div v-else class="bars-list">
            <div
              v-for="item in summary.error_breakdown"
              :key="item.category"
              class="bar-row"
            >
              <div class="bar-head">
                <span>{{ categoryLabel(item.category) }}</span>
                <strong>{{ item.count }}</strong>
              </div>
              <div class="bar-track" aria-hidden="true">
                <div
                  class="bar-fill"
                  :style="{ width: `${Math.round((item.count / maxErrorCount) * 100)}%` }"
                ></div>
              </div>
            </div>
          </div>
        </div>

        <!-- 24h Missions Checklist -->
        <div class="dash-box">
          <h3>{{ msg.missionsListTitle }}</h3>
          <p v-if="summary.missions.length === 0" class="subtitle">
            {{ msg.noMissionsYet }}
          </p>
          <ul v-else class="mission-list">
            <li v-for="m in summary.missions" :key="m.id" class="mission-row">
              <div class="mission-check">
                <input
                  :id="`mission-${m.id}`"
                  type="checkbox"
                  :checked="m.mission_done"
                  :aria-label="m.mission_24h"
                  @change="dashboardStore.toggleMission(m.id, !m.mission_done)"
                />
                <div class="mission-body" :class="{ done: m.mission_done }">
                  <JapaneseText :text="m.mission_24h" />
                  <label :for="`mission-${m.id}`" class="mission-meta">
                    {{ m.date }} · {{ m.mode }} · {{ m.cluster_title }}
                  </label>
                </div>
              </div>
            </li>
          </ul>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-bottom: 18px;
}

.stat-tile {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 14px;
}

.stat-label {
  font-size: 0.76rem;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.stat-num {
  font-size: 1.5rem;
  font-weight: 700;
  margin-top: 6px;
}

.dash-columns {
  display: grid;
  grid-template-columns: 1fr 1.3fr;
  gap: 14px;
}

.dash-box {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 16px;
}

.bars-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.bar-head {
  display: flex;
  justify-content: space-between;
  font-size: 0.88rem;
  margin-bottom: 4px;
}

.bar-track {
  height: 9px;
  background: rgba(255, 255, 255, 0.08);
  border-radius: 999px;
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #6366f1, #38bdf8);
  border-radius: 999px;
}

.mission-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.mission-check {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.mission-meta {
  font-size: 0.78rem;
  color: var(--text-muted);
  cursor: pointer;
}

.mission-check input {
  margin-top: 4px;
  width: 17px;
  height: 17px;
  accent-color: #10b981;
}

.mission-body {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.mission-body.done {
  color: #9fb0c9;
  text-decoration: line-through;
}

@media (max-width: 780px) {
  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .dash-columns {
    grid-template-columns: 1fr;
  }
}
</style>
