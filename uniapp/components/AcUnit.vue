<script setup>
import { computed } from 'vue'

const props = defineProps({
  def: { type: Object, required: true },
  star: { type: Number, default: 1 },
  hp: { type: Number, default: null },
  maxHp: { type: Number, default: 0 },
  shield: { type: Number, default: 0 },
  dead: { type: Boolean, default: false },
  selected: { type: Boolean, default: false },
  showCost: { type: Boolean, default: false },
  showFaction: { type: Boolean, default: true },
  compact: { type: Boolean, default: false },
})

const hpPct = computed(() => {
  if (props.hp === null || props.hp === undefined || !props.maxHp) return 100
  return Math.max(0, Math.min(100, Math.round((props.hp / props.maxHp) * 100)))
})
const shieldPct = computed(() => {
  if (!props.shield || !props.maxHp) return 0
  return Math.max(0, Math.min(100, Math.round((props.shield / props.maxHp) * 100)))
})
</script>

<template>
  <span
    class="acu"
    :class="[`f-${def.faction}`, `star-${star}`, { dead, selected, compact }]"
  >
    <img class="acu-img" :src="def.image" :alt="def.alias" loading="lazy" draggable="false" />
    <i v-if="showFaction" class="acu-fac">{{ def.faction }}</i>
    <i v-if="showCost" class="acu-cost">{{ def.cost }}</i>
    <span class="acu-stars">{{ '★'.repeat(star) }}</span>
    <div v-if="hp !== null && hp !== undefined && maxHp" class="acu-hp">
      <i class="acu-hp-fill" :class="{ low: hpPct <= 35 }" :style="{ width: hpPct + '%' }"></i>
      <i v-if="shield > 0" class="acu-hp-shield" :style="{ width: shieldPct + '%' }"></i>
    </div>
    <span v-if="dead" class="acu-dead"></span>
  </span>
</template>

<style scoped>
.acu {
  position: relative;
  display: block;
  width: 100%;
  height: 100%;
  border-radius: 8px;
  overflow: hidden;
  background: #1c1a18;
  border: 1px solid var(--line);
  transition: border-color 0.16s ease, transform 0.16s ease, filter 0.2s ease, opacity 0.2s ease;
}
.acu.selected { border-color: var(--amber); box-shadow: 0 0 0 2px rgba(219, 162, 63, 0.35); transform: translateY(-1px); }
.acu.dead { filter: grayscale(1) brightness(0.55); opacity: 0.55; }
.acu-img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: 50% 18%; display: block; }
.acu-fac {
  position: absolute;
  left: 3px;
  top: 3px;
  padding: 0 3px;
  height: 12px;
  line-height: 12px;
  border-radius: 3px;
  font-style: normal;
  font-size: 7.5px;
  font-weight: 800;
  letter-spacing: 0.02em;
  color: #0d0c0b;
  background: var(--accent-2);
}
.f-T .acu-fac { background: var(--accent); color: #180a04; }
.acu-cost {
  position: absolute;
  right: 3px;
  top: 3px;
  min-width: 13px;
  height: 13px;
  padding: 0 2px;
  border-radius: 3px;
  font-style: normal;
  font-size: 8.5px;
  font-weight: 800;
  line-height: 13px;
  text-align: center;
  color: #14110d;
  background: var(--amber);
  font-family: var(--font-num);
}
.acu-stars {
  position: absolute;
  left: 3px;
  bottom: 4px;
  font-size: 8px;
  line-height: 1;
  letter-spacing: -0.5px;
  color: #d9d2c4;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.9);
}
.star-2 .acu-stars { color: #9fe0ff; }
.star-3 .acu-stars { color: var(--amber); font-size: 9px; }
.acu-hp {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 4px;
  background: rgba(0, 0, 0, 0.62);
  display: flex;
  flex-direction: row-reverse;
}
.acu-hp-fill { height: 100%; background: var(--green); transition: width 0.22s linear; }
.acu-hp-fill.low { background: var(--red); }
.acu-hp-shield { height: 100%; background: var(--accent-2); transition: width 0.22s linear; opacity: 0.92; }
.acu-dead {
  position: absolute;
  inset: 0;
  display: block;
  background:
    linear-gradient(45deg, transparent 47%, rgba(229, 72, 77, 0.6) 47%, rgba(229, 72, 77, 0.6) 53%, transparent 53%),
    linear-gradient(-45deg, transparent 47%, rgba(229, 72, 77, 0.6) 47%, rgba(229, 72, 77, 0.6) 53%, transparent 53%);
}
.acu.compact .acu-fac, .acu.compact .acu-cost { display: none; }
</style>
