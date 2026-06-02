Page({
  data: {
    loading: false,
    error: '',
    timer: null,

    // 本地后端接口。正式部署后改成 HTTPS 域名。
    apiUrl: 'http://127.0.0.1:8000/api/healthdesk/latest',
    controlApiUrl: 'http://127.0.0.1:8000/api/healthdesk/control',

    dailyStats: {
      date: '',
      headDownCount: 0,
      eyeFatigueCount: 0,
    },
    scoreHistory: [],
    displayScore: 96,
    displayScoreText: '优秀',
    displayRiskClass: 'theme-normal',
    displayRiskLabel: '正常',
    displayRiskIcon: '🟢',
    displayHeroTitle: '健康在线',
    displayHeroSubtitle: '当前状态良好，请继续保持',
    displayHealthText: '状态良好',

    _lastHeadDown: false,
    _lastEyeFatigue: false,

    health: {
      temperature: '--',
      humidity: '--',
      light_value: '--',
      light_status: 'unknown',
      pir: 0,
      person_detected: false,
      is_sitting: false,
      pose_detected: false,
      posture_status: 'unknown',
      head_down: false,
      head_down_seconds: 0,
      face_detected: false,
      eyes_closed: false,
      closed_eye_seconds: 0,
      eye_status: 'unknown',
      blink_count: 0,
      sitting_seconds: 0,
      sitting_minutes: 0,
      fan_state: 0,
      led_state: 0,
      buzzer_state: 0,
      alert_count: 0,
      risk_level: 'normal',
      health_status: 'unknown',
      health_advice: '暂无建议',
      advice_source: 'unknown',
      voice_queued: false
    },

    updatedAt: '',

    control: {
      control_mode: 'auto',
      manual_led_state: 0,
      manual_fan_level: 0
    },
    controlSaving: false,

    view: {
      healthScore: 96,
      scoreText: '优秀',
      scoreDesc: '当前状态稳定',
      riskClass: 'theme-normal',
      riskLabel: '正常',
      riskIcon: '🟢',
      heroTitle: '健康在线',
      heroSubtitle: '当前状态良好，请继续保持',
      postureText: '未知',
      eyeText: '未知',
      healthText: '未知',
      sitText: '未检测',
      tempText: '--',
      humidityText: '--',
      lightValueText: '--',
      deviceSummary: '设备运行正常',
      onlineText: '云端同步中',
      updatedText: '暂无更新时间',
      progress: {
        sitting: 0,
        headDown: 0,
        eye: 0,
        comfort: 90,
        light: 0
      }
    }
  },

  onLoad() {
    this.loadDailyStats()
    this.fetchLatestData()
    const timer = setInterval(() => {
      this.fetchLatestData()
    }, 1000)
    this.setData({ timer })
  },

  loadDailyStats() {
    const today = this.todayKey()
    try {
      const saved = wx.getStorageSync('dailyStats') || {}
      if (saved.date === today) {
        this.setData({ dailyStats: saved })
      } else {
        const fresh = { date: today, headDownCount: 0, eyeFatigueCount: 0 }
        wx.setStorageSync('dailyStats', fresh)
        this.setData({ dailyStats: fresh })
      }
    } catch (e) {
      this.setData({ dailyStats: { date: today, headDownCount: 0, eyeFatigueCount: 0 } })
    }
  },

  todayKey() {
    const now = new Date()
    return `${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}-${String(now.getDate()).padStart(2,'0')}`
  },

  updateDailyStats(health) {
    const stats = Object.assign({}, this.data.dailyStats)
    let changed = false

    const isHeadDownWarning = (health.health_status === 'posture_warning')
    if (isHeadDownWarning && !this.data._lastHeadDown) {
      stats.headDownCount += 1
      changed = true
    }
    this.setData({ _lastHeadDown: isHeadDownWarning })

    const isEyeFatigueWarning = (health.health_status === 'eye_fatigue_warning')
    if (isEyeFatigueWarning && !this.data._lastEyeFatigue) {
      stats.eyeFatigueCount += 1
      changed = true
    }
    this.setData({ _lastEyeFatigue: isEyeFatigueWarning })

    if (changed) {
      this.setData({ dailyStats: stats })
      try { wx.setStorageSync('dailyStats', stats) } catch (e) {}
    }
  },

  updateScoreHistory(score) {
    // 每 6 秒取最低分生成一个柱子，仅更新趋势图
    if (!this._scoreWindow) {
      this._scoreWindow = { min: score, count: 1, startTime: Date.now() }
    } else {
      this._scoreWindow.count += 1
      if (score < this._scoreWindow.min) {
        this._scoreWindow.min = score
      }
    }

    if (Date.now() - this._scoreWindow.startTime >= 6000) {
      const history = this.data.scoreHistory.slice(-19)
      history.push(this._scoreWindow.min)
      this.setData({
        scoreHistory: history,
        'view.scoreDesc': this._scoreWindow.min >= 90 ? '健康状态很稳' : this._scoreWindow.min >= 75 ? '建议稍作调整' : '建议立即干预'
      })
      this._scoreWindow = null
    }
  },

  onUnload() {
    if (this.data.timer) {
      clearInterval(this.data.timer)
      this.setData({ timer: null })
    }
  },

  onPullDownRefresh() {
    this.fetchLatestData(() => {
      wx.stopPullDownRefresh()
    })
  },

  fetchLatestData(done) {
    this.setData({ loading: true, error: '' })

    wx.request({
      url: this.data.apiUrl,
      method: 'GET',
      success: (res) => {
        const body = res.data || {}

        if (!body.success) {
          this.setData({
            error: body.message || body.error || '后端返回失败',
            loading: false
          })
          if (done) done()
          return
        }

        const health = body.data || {}
        const view = this.buildViewData(health, body.updated_at || '')

        // 评分球和趋势分离：不每秒覆盖，由 6 秒批次统一刷新
        const viewForDisplay = Object.assign({}, view)
        // 只有趋势图走 6 秒批次，评分和 hero 卡片 1 秒实时更新
        delete viewForDisplay.scoreDesc

        this.setData({
          health,
          updatedAt: body.updated_at || '',
          view: viewForDisplay,
          control: body.control || this.data.control,
          loading: false,
          displayScore: view.healthScore,
          displayScoreText: view.scoreText,
          displayRiskClass: view.riskClass,
          displayRiskLabel: view.riskLabel,
          displayRiskIcon: view.riskIcon,
          displayHeroTitle: view.heroTitle,
          displayHeroSubtitle: view.heroSubtitle,
          displayHealthText: view.healthText
        })

        this.updateDailyStats(health)
        this.updateScoreHistory(view.healthScore)
        if (done) done()
      },
      fail: (err) => {
        this.setData({
          error: '请求后端失败，请确认 FastAPI 后端正在运行',
          loading: false
        })
        console.error(err)
        if (done) done()
      }
    })
  },

  buildViewData(health, updatedAt) {
    const risk = health.risk_level || 'normal'
    const healthStatus = health.health_status || 'unknown'
    const postureStatus = health.posture_status || 'unknown'
    const eyeStatus = health.eye_status || 'unknown'
    const lightStatus = health.light_status || 'unknown'

    const postureTextMap = {
      normal: '坐姿正常',
      head_down: '低头提醒',
      hunch_back: '驼背风险',
      lying_on_desk: '伏案风险',
      absent: '暂时离座',
      unknown: '未知'
    }

    const eyeTextMap = {
      normal: '眼部正常',
      eyes_closed: '闭眼中',
      fatigue_warning: '疲劳预警',
      eye_occluded: '眼部遮挡',
      unknown: '未知'
    }

    const lightTextMap = {
      dark: '光线偏暗',
      normal: '光线适中',
      bright: '光线充足',
      unknown: '未知'
    }

    const lightAdviceMap = {
      dark: '环境偏暗，系统已自动开启桌面照明',
      normal: '当前光照舒适，适合学习',
      bright: '环境光照充足，桌面灯保持关闭',
      unknown: '等待光照传感器数据'
    }

    const healthTextMap = {
      normal: '状态良好',
      posture_warning: '姿态提醒',
      eye_fatigue_warning: '用眼提醒',
      long_sitting: '久坐提醒',
      temperature_high: '温度偏高',
      high_risk: '高风险',
      absent: '用户离座',
      unknown: '未知'
    }

    const riskMap = {
      normal: {
        label: '正常',
        icon: '🟢',
        theme: 'theme-normal',
        heroTitle: '健康在线',
        heroSubtitle: '当前状态良好，请继续保持'
      },
      attention: {
        label: '注意',
        icon: '🟡',
        theme: 'theme-attention',
        heroTitle: '需要注意',
        heroSubtitle: '检测到轻微风险，建议及时调整'
      },
      warning: {
        label: '预警',
        icon: '🟠',
        theme: 'theme-warning',
        heroTitle: '健康预警',
        heroSubtitle: '建议暂停片刻，调整状态'
      },
      danger: {
        label: '高风险',
        icon: '🔴',
        theme: 'theme-danger',
        heroTitle: '高风险告警',
        heroSubtitle: '建议立即休息并调整姿态'
      }
    }

    const riskView = riskMap[risk] || riskMap.normal

    const sittingMinutes = this.toNumber(health.sitting_minutes, 0)
    const sittingSeconds = this.toNumber(health.sitting_seconds, 0)
    const temperature = this.toNumber(health.temperature, 0)
    const humidity = this.toNumber(health.humidity, 0)
    const lightValue = this.toNumber(health.light_value, 0)

    const healthScore = this.calcHealthScore({
      risk,
      healthStatus,
      sittingMinutes,
      temperature,
      humidity,
      lightStatus
    })

    const scoreText = this.scoreLabel(healthScore)

    const deviceNames = []
    if (Number(health.fan_state) === 1) deviceNames.push('风扇')
    if (Number(health.led_state) === 1) deviceNames.push('桌面灯')

    const deviceSummary = deviceNames.length > 0
      ? `联动设备：${deviceNames.join(' / ')}`
      : '设备待命，运行正常'

    const comfort = this.calcComfort(temperature, humidity)

    return {
      healthScore,
      scoreText,
      scoreDesc: healthScore >= 90 ? '健康状态很稳' : healthScore >= 75 ? '建议稍作调整' : '建议立即干预',
      riskClass: riskView.theme,
      riskLabel: riskView.label,
      riskIcon: riskView.icon,
      heroTitle: riskView.heroTitle,
      heroSubtitle: riskView.heroSubtitle,
      postureText: postureTextMap[postureStatus] || postureStatus,
      eyeText: eyeTextMap[eyeStatus] || eyeStatus,
      lightText: lightTextMap[lightStatus] || lightStatus,
      lightAdvice: lightAdviceMap[lightStatus] || '等待光照传感器数据',
      healthText: healthTextMap[healthStatus] || healthStatus,
      sitText: health.is_sitting ? '在座' : '离座',
      tempText: `${temperature.toFixed(1)}℃`,
      humidityText: `${humidity.toFixed(0)}%`,
      lightValueText: `${lightValue}`,
      deviceSummary,
      onlineText: '云端数据已同步',
      updatedText: this.formatNow(),
      progress: {
        sitting: this.clamp(Math.round((sittingMinutes / 10) * 100), 0, 100),
        comfort,
        light: this.clamp(Math.round((lightValue / 100) * 100), 0, 100)
      }
    }
  },

  calcHealthScore(params) {
    let score = 100

    if (params.risk === 'attention') score -= 10
    if (params.risk === 'warning') score -= 24
    if (params.risk === 'danger') score -= 42

    if (params.healthStatus === 'posture_warning') score -= 8
    if (params.healthStatus === 'eye_fatigue_warning') score -= 14
    if (params.healthStatus === 'long_sitting') score -= 12
    if (params.healthStatus === 'high_risk') score -= 26

    score -= Math.min(10, Math.floor(params.sittingMinutes / 10) * 5)

    if (params.temperature >= 28) score -= 6
    if (params.humidity < 30 || params.humidity > 80) score -= 4
    if (params.lightStatus === 'dark') score -= 4

    return this.clamp(score, 35, 100)
  },

  calcComfort(temp, humidity) {
    let score = 100
    score -= Math.abs(temp - 26) * 7
    score -= Math.abs(humidity - 55) * 0.8
    return this.clamp(Math.round(score), 0, 100)
  },

  scoreLabel(score) {
    if (score >= 92) return '优秀'
    if (score >= 80) return '良好'
    if (score >= 65) return '注意'
    return '预警'
  },

  formatNow() {
    const now = new Date()
    const y = now.getFullYear()
    const mo = String(now.getMonth() + 1).padStart(2, '0')
    const d = String(now.getDate()).padStart(2, '0')
    const hh = String(now.getHours()).padStart(2, '0')
    const mm = String(now.getMinutes()).padStart(2, '0')
    const ss = String(now.getSeconds()).padStart(2, '0')
    return `${y}-${mo}-${d} ${hh}:${mm}:${ss}`
  },

  formatHuaweiTime(value) {
    if (!value) return ''
    // 兼容 20260529T111843Z
    const text = String(value)
    if (text.length >= 15 && text.indexOf('T') > -1) {
      const y = text.slice(0, 4)
      const m = text.slice(4, 6)
      const d = text.slice(6, 8)
      const hh = text.slice(9, 11)
      const mm = text.slice(11, 13)
      const ss = text.slice(13, 15)
      return `${y}-${m}-${d} ${hh}:${mm}:${ss}`
    }
    return text
  },

  toNumber(value, defaultValue) {
    const n = Number(value)
    return Number.isFinite(n) ? n : defaultValue
  },

  clamp(value, min, max) {
    return Math.max(min, Math.min(max, value))
  },

  setControl(partial) {
    const nextControl = Object.assign({}, this.data.control, partial)

    this.setData({
      control: nextControl,
      controlSaving: true
    })

    wx.request({
      url: this.data.controlApiUrl,
      method: 'POST',
      data: nextControl,
      success: (res) => {
        const body = res.data || {}
        if (body.success) {
          this.setData({
            control: body.control || nextControl,
            controlSaving: false
          })
          // 延迟刷新：等 Python 收到控制指令并上传华为云后拉最新数据
          setTimeout(() => {
            this.fetchLatestData()
          }, 1500)
        } else {
          this.setData({ controlSaving: false })
          wx.showToast({
            title: '控制失败',
            icon: 'none'
          })
        }
      },
      fail: () => {
        this.setData({ controlSaving: false })
        wx.showToast({
          title: '后端未连接',
          icon: 'none'
        })
      }
    })
  },

  switchToAuto() {
    this.setControl({ control_mode: 'auto' })
  },

  switchToManual() {
    this.setControl({ control_mode: 'manual' })
  },

  toggleManualLed() {
    const current = Number(this.data.control.manual_led_state || 0)
    this.setControl({
      control_mode: 'manual',
      manual_led_state: current === 1 ? 0 : 1
    })
  },

  setFanLevel(e) {
    const level = Number(e.currentTarget.dataset.level || 0)
    this.setControl({
      control_mode: 'manual',
      manual_fan_level: level
    })
  }
})
