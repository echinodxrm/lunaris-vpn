<template>
  <div class="min-h-screen bg-[#0A0A0C] text-white font-sans flex flex-col items-center relative overflow-hidden selection:bg-blue-500/30">
    
    <div class="absolute top-[-10%] left-[-10%] w-72 h-72 bg-blue-600 rounded-full mix-blend-screen filter blur-[100px] opacity-20 pointer-events-none"></div>
    <div class="absolute bottom-[-10%] right-[-10%] w-72 h-72 bg-purple-600 rounded-full mix-blend-screen filter blur-[100px] opacity-20 pointer-events-none"></div>

    <header class="w-full p-6 flex justify-between items-center z-10">
      <h1 class="text-xl font-semibold tracking-widest uppercase text-white/90">Lunaris</h1>
      <div class="bg-white/5 backdrop-blur-md px-4 py-1.5 rounded-full border border-white/10 flex items-center gap-2 shadow-lg">
        <div class="w-2 h-2 rounded-full transition-colors duration-500" 
             :class="isActive ? 'bg-green-400 shadow-[0_0_8px_#4ade80]' : 'bg-red-500'"></div>
        <span class="text-xs font-medium tracking-wide">{{ isActive ? 'АКТИВЕН' : 'ОТКЛЮЧЕН' }}</span>
      </div>
    </header>

    <main class="flex-1 flex flex-col items-center justify-center z-10 w-full px-6 pb-8">
      
      <div class="relative w-64 h-64 flex items-center justify-center mb-12 mt-4">
        <div v-if="isActive" class="absolute inset-0 bg-blue-500 rounded-full animate-ping opacity-10"></div>
        <div v-if="isActive" class="absolute inset-4 bg-blue-500/50 rounded-full animate-pulse blur-xl"></div>
        
        <button 
          @click="connectVPN"
          class="relative w-48 h-48 rounded-full flex flex-col items-center justify-center transition-all duration-300 active:scale-95"
          :class="isActive 
            ? 'bg-gradient-to-tr from-blue-600 to-indigo-400 shadow-[0_0_50px_rgba(59,130,246,0.4)]' 
            : 'bg-gradient-to-tr from-gray-800 to-gray-700 shadow-xl'"
        >
          <svg xmlns="http://www.w3.org/2000/svg" class="h-14 w-14 mb-2 text-white drop-shadow-md transition-transform" :class="{'scale-110': isActive}" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M13 10V3L4 14h7v7l9-11h-7z" />
          </svg>
          <span class="font-bold tracking-widest text-xs uppercase text-white/90">
            {{ isActive ? 'Connected' : 'Connect' }}
          </span>
        </button>
      </div>

      <div class="w-full max-w-sm bg-white/[0.03] backdrop-blur-2xl border border-white/10 rounded-3xl p-6 shadow-2xl">
        <div class="flex justify-between items-end mb-4">
          <div>
            <p class="text-white/50 text-xs tracking-wider uppercase mb-1">Осталось времени</p>
            <p class="text-3xl font-light text-white">{{ daysLeft }} <span class="text-sm font-normal text-white/50 lowercase">дней</span></p>
          </div>
          <button class="bg-white/10 hover:bg-white/20 transition-colors px-4 py-2 rounded-xl text-xs font-semibold tracking-wide border border-white/5">
            ПРОДЛИТЬ
          </button>
        </div>
        
        <div class="w-full bg-black/50 rounded-full h-1.5 mb-5 overflow-hidden border border-white/5">
          <div class="bg-gradient-to-r from-blue-500 to-indigo-400 h-1.5 rounded-full transition-all duration-1000 ease-out" 
               :style="{ width: progressPercentage + '%' }"></div>
        </div>

        <div class="flex justify-between items-center text-xs tracking-wide text-white/50 border-t border-white/10 pt-4 mt-2">
          <span class="flex items-center gap-2">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" /></svg>
            Устройства
          </span>
          <span class="font-medium text-white">{{ activeDevices }} / {{ maxDevices }}</span>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'

// В реальном приложении эти данные прилетят с нашего FastAPI бэкенда 
// при монтировании компонента после валидации initData
const isActive = ref(true)
const daysLeft = ref(12)
const activeDevices = ref(1)
const maxDevices = ref(3)

const progressPercentage = computed(() => {
  return Math.min((daysLeft.value / 30) * 100, 100)
})

const connectVPN = () => {
  const tg = window.Telegram?.WebApp
  
  // Taptic Engine (вибрация при нажатии как в iOS)
  if (tg && tg.HapticFeedback) {
    tg.HapticFeedback.impactOccurred('heavy')
  }

  if (!isActive.value) {
    // Если подписка кончилась, кнопка "Connect" кидает на меню оплаты (или открывает модалку)
    if(tg) tg.showAlert("Ваша подписка неактивна. Пожалуйста, продлите доступ.")
    return
  }
  
  // Здесь мы делаем запрос к Hiddify/FastAPI за ссылкой (hiddify://...)
  // window.location.href = "hiddify://install-config?url=..."
  
  if (tg) {
    tg.showAlert("Открываю Hiddify с вашим персональным конфигом! 🚀")
  } else {
    alert("Клик по кнопке подключения (работает внутри Telegram)")
  }
}

onMounted(() => {
  // Настраиваем Telegram Mini App под наш дизайн
  const tg = window.Telegram?.WebApp
  if (tg) {
    tg.ready()
    tg.expand() // Раскрываем на весь экран
    
    // Красим верхнюю полоску Telegram в цвет нашего глубокого фона, чтобы не было белой/серой рамки
    tg.setHeaderColor('#0A0A0C')
    tg.setBackgroundColor('#0A0A0C')
  }
})
</script>