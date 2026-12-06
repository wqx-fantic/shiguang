import { createApp } from 'vue'
import router from './router'
import App from './App.vue'
import { enableNativeAppBehavior } from './utils/nativeApp'
import { installStandaloneFlag } from './utils/pwaViewport'
import './styles/main.css'

enableNativeAppBehavior()
installStandaloneFlag()

createApp(App).use(router).mount('#app')
