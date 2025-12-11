const API_BASE_URL = 'https://your-ngrok-url.ngrok.io'; // ⚠️ 修改为你的实际地址

Page({
  data: {
    petName: '不丢',
    speciesIndex: 0,
    speciesOptions: ['🐶 狗狗', '🐱 猫咪'],
    speciesMap: ['dog', 'cat'],
    conversationHistory: [],
    humanRecording: false,
    petRecording: false,
    isTranslating: false,
    scrollToView: '',
    recorderManager: null
  },

  onLoad() {
    this.data.recorderManager = wx.getRecorderManager();
    this.setupRecorderListeners();
  },

  setupRecorderListeners() {
    const recorder = this.data.recorderManager;

    recorder.onStop((res) => {
      console.log('🎙️ 录音结束', res);
      const { tempFilePath } = res;
      
      if (this.data.humanRecording) {
        this.translateHumanToPet(tempFilePath);
      } else if (this.data.petRecording) {
        this.translatePetToHuman(tempFilePath);
      }
    });

    recorder.onError((err) => {
      console.error('❌ 录音错误', err);
      wx.showToast({ title: '录音失败', icon: 'none' });
    });
  },

  onPetNameInput(e) {
    this.setData({ petName: e.detail.value });
  },

  onSpeciesChange(e) {
    this.setData({ speciesIndex: e.detail.value });
  },

  // ========== 人类录音 ==========
  startHumanRecord() {
    this.setData({ humanRecording: true });
    this.data.recorderManager.start({
      duration: 60000,
      sampleRate: 16000,
      numberOfChannels: 1,
      encodeBitRate: 96000,
      format: 'mp3'
    });
    
    wx.vibrateShort();
  },

  stopHumanRecord() {
    this.setData({ humanRecording: false });
    this.data.recorderManager.stop();
  },

  // ========== 宠物录音 ==========
  startPetRecord() {
    this.setData({ petRecording: true });
    this.data.recorderManager.start({
      duration: 60000,
      sampleRate: 16000,
      numberOfChannels: 1,
      encodeBitRate: 96000,
      format: 'mp3'
    });
    
    wx.vibrateShort();
  },

  stopPetRecord() {
    this.setData({ petRecording: false });
    this.data.recorderManager.stop();
  },

  // ========== 人→宠物翻译 ==========
  translateHumanToPet(audioPath) {
    this.setData({ isTranslating: true });

    wx.uploadFile({
      url: `${API_BASE_URL}/human_to_pet`,
      filePath: audioPath,
      name: 'audio',
      formData: {
        pet_species: this.data.speciesMap[this.data.speciesIndex],
        pet_name: this.data.petName
      },
      success: (res) => {
        const data = JSON.parse(res.data);
        
        if (data.status === 'success') {
          const history = this.data.conversationHistory;
          
          // 添加人类消息
          history.push({
            type: 'human',
            speaker: '你',
            content: data.human_speech,
            timestamp: this.getTimeString(),
            details: `AI理解：${data.ai_understanding}`
          });

          // 添加宠物响应
          history.push({
            type: 'pet',
            speaker: this.data.petName,
            content: data.pet_response.translation,
            timestamp: this.getTimeString(),
            details: `行为：${data.pet_response.behavior.vocalization}`
          });

          this.setData({
            conversationHistory: history,
            scrollToView: `msg-${history.length - 1}`
          });
        }
      },
      fail: (err) => {
        console.error('❌ 翻译失败', err);
        wx.showToast({ title: '翻译失败，请重试', icon: 'none' });
      },
      complete: () => {
        this.setData({ isTranslating: false });
      }
    });
  },

  // ========== 宠物→人翻译 ==========
  translatePetToHuman(audioPath) {
    this.setData({ isTranslating: true });

    wx.uploadFile({
      url: `${API_BASE_URL}/pet_to_human`,
      filePath: audioPath,
      name: 'audio',
      formData: {
        pet_species: this.data.speciesMap[this.data.speciesIndex],
        pet_name: this.data.petName
      },
      success: (res) => {
        const data = JSON.parse(res.data);
        
        if (data.status === 'success') {
          const history = this.data.conversationHistory;
          
          history.push({
            type: 'pet-voice',
            speaker: `${this.data.petName}的声音`,
            content: data.formatted_message,
            timestamp: this.getTimeString(),
            details: null
          });

          this.setData({
            conversationHistory: history,
            scrollToView: `msg-${history.length - 1}`
          });
        }
      },
      fail: (err) => {
        console.error('❌ 翻译失败', err);
        wx.showToast({ title: '翻译失败，请重试', icon: 'none' });
      },
      complete: () => {
        this.setData({ isTranslating: false });
      }
    });
  },

  getTimeString() {
    const now = new Date();
    return `${now.getHours()}:${String(now.getMinutes()).padStart(2, '0')}`;
  }
});