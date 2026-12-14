import { computed } from "vue";
import { useAppStore } from "../../stores/appStore";
import { MESSAGES } from "./messages";
import type { Cluster, ErrorCategory } from "../types/api";

export function useI18n() {
  const appStore = useAppStore();
  const msg = computed(() => MESSAGES[appStore.lang]);

  function clusterTitle(cluster: Cluster | null): string {
    if (!cluster) return "—";
    const copy = msg.value.builtinClusters[cluster.id];
    return copy ? copy.title : cluster.title;
  }

  function clusterRule(cluster: Cluster | null): string {
    if (!cluster) return "";
    const copy = msg.value.builtinClusters[cluster.id];
    return copy ? copy.decision_rule : cluster.decision_rule;
  }

  function categoryLabel(cat: ErrorCategory): string {
    return msg.value.categoryLabels[cat] ?? cat;
  }

  function formatTaskLine(mission: string): string {
    const clean = mission.trim() || "...";
    return appStore.lang === "fr"
      ? `- [ ] Placer « ${clean} » dans une vraie conversation`
      : `- [ ] Use « ${clean} » in a real conversation`;
  }

  function formatLastPracticed(date: string | null): string {
    if (!date) return msg.value.neverPracticed;
    return appStore.lang === "fr" ? `Dernière : ${date}` : `Last: ${date}`;
  }

  function formatSessionsCount(count: number): string {
    return appStore.lang === "fr"
      ? `${count} session(s)`
      : `${count} session${count === 1 ? "" : "s"}`;
  }

  return {
    lang: computed(() => appStore.lang),
    msg,
    clusterTitle,
    clusterRule,
    categoryLabel,
    formatTaskLine,
    formatLastPracticed,
    formatSessionsCount,
  };
}
