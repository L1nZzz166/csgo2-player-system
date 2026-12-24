<script setup>
import { REGIONS } from '@/utils/format'

defineProps({
  modelValue: { type: String, default: 'All' },
})
defineEmits(['update:modelValue'])
</script>

<template>
  <div class="region-tabs" role="tablist">
    <button
      v-for="item in REGIONS"
      :key="item.value"
      type="button"
      role="tab"
      :class="{ on: modelValue === item.value }"
      :aria-selected="modelValue === item.value"
      @click="$emit('update:modelValue', item.value)"
    >
      {{ item.label }}
    </button>
  </div>
</template>
