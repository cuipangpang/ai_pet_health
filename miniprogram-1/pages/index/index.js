Page({
  data: {
    showDiagnosis: false,
    imgSrc: '',
    mode: 'oral',
    loading: false,
    hasReport: false,
    report: null,
    
    departments: [
      { id: 'oral', name: '口腔', icon: '🦷' },
      { id: 'skin', name: '皮肤', icon: '🩹' },
      { id: 'ear', name: '耳道', icon: '👂' },
      { id: 'eye', name: '眼科', icon: '👁️' },
      { id: 'poop', name: '排泄物', icon: '💩' },
      { id: 'vomit', name: '呕吐物', icon: '🤮' },
      { id: 'breed', name: '品种', icon: '🐕' },
      { id: 'emotion', name: '情绪', icon: '😺' },
      { id: 'behavior', name: '行为', icon: '🏃' },
      { id: 'exotic', name: '异宠', icon: '🦎' }
    ]
  },

  onLoad() {
    console.log('✅ 首页加载完成');
  },

  // 跳转到对话翻译
  goToConversation() {
    console.log('🎙️ 点击对话翻译');
    wx.navigateTo({
      url: '/pages/conversation',
      success: () => {
        console.log('✅ 跳转对话页面成功');
      },
      fail: (err) => {
        console.error('❌ 跳转失败', err);
        wx.showModal({
          title: '跳转失败',
          content: '请检查 app.json 是否已注册 conversation 页面',
          showCancel: false
        });
      }
    });
  },

  // 跳转到音频诊断
  goToAudio() {
    console.log('🎤 点击音频翻译');
    wx.navigateTo({
      url: '/pages/audio',
      success: () => {
        console.log('✅ 跳转音频页面成功');
      },
      fail: (err) => {
        console.error('❌ 跳转失败', err);
        wx.showModal({
          title: '跳转失败',
          content: '请检查 app.json 是否已注册 audio 页面',
          showCancel: false
        });
      }
    });
  },

  // 展开/折叠诊断区
  toggleDiagnosis() {
    this.setData({
      showDiagnosis: !this.data.showDiagnosis
    });
  },

  // 切换科室
  changeMode(e) {
    const val = e.currentTarget.dataset.val;
    this.setData({ mode: val });
  },

  // 选择图片
  chooseImage() {
    wx.chooseMedia({
      count: 1,
      mediaType: ['image'],
      sourceType: ['album', 'camera'],
      sizeType: ['compressed'],
      success: (res) => {
        const tempFilePath = res.tempFiles[0].tempFilePath;
        console.log('📸 图片选择成功:', tempFilePath);
        
        this.setData({ 
          imgSrc: tempFilePath,
          hasReport: false,
          report: null
        });
      },
      fail: (err) => {
        console.error('❌ 选图失败:', err);
        wx.showToast({ 
          title: '选择图片失败', 
          icon: 'none' 
        });
      }
    });
  },

  // 开始诊断
  startAnalyze() {
    if (!this.data.imgSrc) {
      return wx.showToast({ 
        title: '请先上传照片', 
        icon: 'none' 
      });
    }

    this.setData({ loading: true, hasReport: false, report: null });

    const SERVER_URL = "https://untame-interspersedly-teodora.ngrok-free.dev/analyze"; // ⚠️ 修改为你的实际地址

    wx.uploadFile({
      url: SERVER_URL,
      filePath: this.data.imgSrc,
      name: 'file',
      formData: { 'mode': this.data.mode },
      success: (res) => {
        console.log('📡 服务器返回:', res.data);

        try {
          const apiResponse = JSON.parse(res.data);
          
          if (apiResponse.success) {
            let rawData = apiResponse.data;

            if (typeof rawData === 'string') {
              rawData = rawData.replace(/```json/g, "").replace(/```/g, "").trim();
            }

            let aiData = JSON.parse(rawData);
            
            // 为症状添加颜色标签
            if (aiData.symptoms && Array.isArray(aiData.symptoms)) {
              aiData.symptoms = aiData.symptoms.map(item => {
                let color = '#52c41a';
                if (item.severity && item.severity.includes('重')) color = '#ff4d4f';
                if (item.severity && item.severity.includes('中')) color = '#faad14';
                item.color = color;
                return item;
              });
            }

            this.setData({ 
              report: aiData,
              hasReport: true,
              loading: false
            });

          } else {
            wx.showToast({ 
              title: 'AI分析失败: ' + apiResponse.error, 
              icon: 'none' 
            });
            this.setData({ loading: false });
          }
        } catch (e) {
          console.error('❌ JSON解析错误:', e);
          wx.showToast({ 
            title: '报告生成格式错误', 
            icon: 'none' 
          });
          this.setData({ loading: false });
        }
      },
      fail: (err) => {
        console.error('❌ 网络请求失败:', err);
        wx.showToast({ 
          title: '网络连接超时', 
          icon: 'none' 
        });
        this.setData({ loading: false });
      }
    });
  },

  // 重置所有
  resetAll() {
    this.setData({
      imgSrc: '',
      mode: 'oral',
      loading: false,
      hasReport: false,
      report: null,
      showDiagnosis: false
    });
    wx.showToast({ 
      title: '已重置', 
      icon: 'success' 
    });
  },

  // 继续诊断
  continueWithImage() {
    this.setData({
      hasReport: false,
      report: null,
      showDiagnosis: true
    });
    wx.showToast({ 
      title: '请选择其他科室', 
      icon: 'none' 
    });
  }
});