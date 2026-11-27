<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import BaseModal from '../ui/BaseModal.vue'
import type { PaymentMethod } from '../../api/payments'

const props = defineProps<{
  open: boolean
  saleTotal: string
  totalPaid: string
}>()

const emit = defineEmits<{
  (e: 'update:open', value: boolean): void
  (e: 'record', payload: { amount: string; method: string; idempotency_key: string }): void
  (e: 'success'): void
}>()

function createIdempotencyKey(): string {
  if (typeof crypto.randomUUID === 'function') return crypto.randomUUID()

  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 0x0f) | 0x40
  bytes[8] = (bytes[8] & 0x3f) | 0x80
  const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0'))

  return `${hex.slice(0, 4).join('')}-${hex.slice(4, 6).join('')}-${hex.slice(6, 8).join('')}-${hex.slice(8, 10).join('')}-${hex.slice(10).join('')}`
}

const method = ref<PaymentMethod>('PIX')
const amount = ref('')
const idempotencyKey = ref(createIdempotencyKey())
const originalPayload = ref<{ amount: string; method: string; idempotency_key: string } | null>(null)
const attemptPending = ref(false)

const remaining = computed(() => {
  const total = Number(props.saleTotal)
  const paid = Number(props.totalPaid)
  const rem = total - paid
  return rem > 0 ? rem.toFixed(2) : '0.00'
})

const remainingNum = computed(() => Number(remaining.value))

const amountError = computed(() => {
  const val = amount.value.trim()
  if (!val) return ''
  const num = Number(val)
  if (isNaN(num) || num <= 0) return 'Informe um valor maior que zero.'
  const decimalPart = val.split('.')[1]
  if (decimalPart && decimalPart.length > 2) return 'Máximo duas casas decimais.'
  if (num > remainingNum.value) return `O valor excede o restante de R$ ${remaining.value}.`
  return ''
})

const isValid = computed(() => {
  return amount.value.trim() !== '' && amountError.value === ''
})

function submit(): void {
  if (!isValid.value) return
  // Se há uma tentativa pendente, reenvia o payload original sem alterar
  if (attemptPending.value && originalPayload.value) {
    emit('record', {
      amount: originalPayload.value.amount,
      method: originalPayload.value.method,
      idempotency_key: originalPayload.value.idempotency_key,
    })
    return
  }
  // Primeiro envio: salva o payload original e marca como pendente
  originalPayload.value = {
    amount: amount.value.trim(),
    method: method.value,
    idempotency_key: idempotencyKey.value,
  }
  attemptPending.value = true
  emit('record', {
    amount: amount.value.trim(),
    method: method.value,
    idempotency_key: idempotencyKey.value,
  })
}

function onRecordSuccess(): void {
  attemptPending.value = false
  originalPayload.value = null
  amount.value = ''
  method.value = 'PIX'
  idempotencyKey.value = createIdempotencyKey()
  emit('success')
}

watch(
  () => props.saleTotal,
  () => {
    const num = Number(amount.value)
    if (!isNaN(num) && num > remainingNum.value) {
      amount.value = ''
    }
  },
)

defineExpose({
  onRecordSuccess,
})
</script>

<template>
  <BaseModal :open="open" @update:open="emit('update:open', $event)" title="Registrar Pagamento" width="480px">
    <template #body>
      <p class="field-hint">
        Valor restante: <strong>R$ {{ remaining }}</strong>
      </p>

      <div v-if="attemptPending" class="feedback feedback-warning" role="alert">
        Tentativa pendente. Os dados estão travados. Clique em "Registrar" para repetir com os mesmos dados.
      </div>

      <div class="form-group">
        <label>Método de Pagamento:</label>
        <select v-model="method" :disabled="attemptPending" class="form-input">
          <option value="PIX">PIX</option>
          <option value="CARTAO">Cartão</option>
        </select>
      </div>

      <div class="form-group">
        <label>Valor do Pagamento (R$):</label>
        <input
          v-model="amount"
          type="text"
          inputmode="decimal"
          placeholder="0,00"
          class="form-input"
          :disabled="attemptPending"
          :class="{ 'form-input-error': amountError }"
        />
        <p v-if="amountError" class="field-error" role="alert">{{ amountError }}</p>
      </div>
    </template>
    <template #footer>
      <button type="button" class="btn" @click="emit('update:open', false)">Cancelar</button>
      <button
        type="button"
        class="btn primary"
        :disabled="!isValid"
        @click="submit"
      >
        Registrar
      </button>
    </template>
  </BaseModal>
</template>

