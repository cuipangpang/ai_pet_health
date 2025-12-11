const recorderManager = wx.getRecorderManager();

Page({
  data: {
    isRecording: false,
    audioPath: '',
    result: null,
    loading: false,
    petType: '猫',
    petTypeIndex: 0,
    mode: 'translation',
    modeIndex: 0,
    recordDuration: 0,
    maxDuration: 10,
    recordProgress: 0,
    
    // ⚠️ 请替换为你的实际 Ngrok 地址
    SERVER_URL: 'https://kenzie-galactophorous-uninterruptedly.ngrok-free.dev',
    
    petTypes: ['猫', '狗', '兔子', '鸟', '仓鼠'],
    modes: [
      { value: 'translation', name: '宠物翻译' },
      { value: 'health', name: '健康检测' },
      { value: 'behavior', name: '行为分析' }
    ]
  },

  onLoad() {
    console.log('✅ 音频页面加载成功');
    console.log('📍 服务器地址:', this.data.SERVER_URL);
    this.initRecorder();
  },

  initRecorder() {
    const that = this;
    
    recorderManager.onStart(() => {
      console.log('🎤 录音开始');
      that.setData({ 
        isRecording: true,
        recordDuration: 0,
        recordProgress: 0
      });
      
      // 启动计时器
      that.recordTimer = setInterval(() => {
        const duration = that.data.recordDuration + 1;
        const progress = Math.min(Math.round((duration / that.data.maxDuration) * 100), 100);
        
        that.setData({ 
          recordDuration: duration,
          recordProgress: progress
        });
        
        // 到达最大时长自动停止
        if (duration >= that.data.maxDuration) {
          that.stopRecord();
        }
      }, 1000);
    });
  
    recorderManager.onStop((res) => {
      console.log('⏹️ 录音结束', res);
      console.log('📁 录音文件:', res.tempFilePath);
      
      // 清除计时器
      if (that.recordTimer) {
        clearInterval(that.recordTimer);
        that.recordTimer = null;
      }
      
      that.setData({
        isRecording: false,
        audioPath: res.tempFilePath
      });
      
      wx.showToast({
        title: `录音完成(${that.data.recordDuration}秒)`,
        icon: 'success',
        duration: 1500
      });
    });
  
    recorderManager.onError((res) => {
      console.error('❌ 录音错误', res);
      
      if (that.recordTimer) {
        clearInterval(that.recordTimer);
        that.recordTimer = null;
      }
      
      that.setData({ isRecording: false, recordDuration: 0 });
      
      wx.showToast({ 
        title: '录音失败:' + (res.errMsg || '未知错误'), 
        icon: 'none',
        duration: 2000
      });
    });
  },

  startRecord() {
    wx.getSetting({
      success: (res) => {
        if (!res.authSetting['scope.record']) {
          wx.authorize({
            scope: 'scope.record',
            success: () => {
              this.doStartRecord();
            },
            fail: () => {
              wx.showModal({
                title: '需要录音权限',
                content: '请在设置中开启录音权限',
                confirmText: '去设置',
                success: (modalRes) => {
                  if (modalRes.confirm) {
                    wx.openSetting();
                  }
                }
              });
            }
          });
        } else {
          this.doStartRecord();
        }
      }
    });
  },

  doStartRecord() {
    console.log('🎙️ 准备开始录音...');
    
    try {
      recorderManager.start({
        duration: 10000,
        sampleRate: 16000,
        numberOfChannels: 1,
        encodeBitRate: 96000,
        format: 'mp3'
      });
      
      console.log('✅ 录音命令已发送');
      
    } catch (err) {
      console.error('❌ 启动录音失败', err);
      wx.showToast({
        title: '启动录音失败',
        icon: 'none'
      });
    }
  },

  stopRecord() {
    console.log('⏹️ 准备停止录音');
    recorderManager.stop();
  },

  onPetTypeChange(e) {
    const index = parseInt(e.detail.value);
    this.setData({
      petTypeIndex: index,
      petType: this.data.petTypes[index]
    });
    console.log('✅ 切换宠物类型:', this.data.petType);
  },

  onModeChange(e) {
    const index = parseInt(e.detail.value);
    this.setData({
      modeIndex: index,
      mode: this.data.modes[index].value
    });
    console.log('✅ 切换分析模式:', this.data.modes[index].name);
  },

  translateAudio() {
    if (!this.data.audioPath) {
      wx.showToast({ 
        title: '请先录音', 
        icon: 'none' 
      });
      return;
    }

    this.setData({ loading: true, result: null });
    
    const uploadUrl = `${this.data.SERVER_URL}/translate_audio`;
    
    console.log('\n========== 开始上传音频 ==========');
    console.log('📍 上传地址:', uploadUrl);
    console.log('📁 音频文件:', this.data.audioPath);
    console.log('🐾 宠物类型:', this.data.petType);
    console.log('🔍 分析模式:', this.data.mode);
    console.log('=====================================\n');

    wx.uploadFile({
      url: uploadUrl,
      filePath: this.data.audioPath,
      name: 'file',
      formData: {
        'pet_type': this.data.petType,
        'mode': this.data.mode
      },
      header: {
        'Content-Type': 'multipart/form-data'
      },
      timeout: 120000,
      
      success: (res) => {
        console.log('\n========== 上传成功 ==========');
        console.log('状态码:', res.statusCode);
        console.log('原始数据:', res.data);
        console.log('===============================\n');
        
        if (res.statusCode !== 200) {
          wx.showModal({
            title: '服务器错误',
            content: `状态码: ${res.statusCode}\n请检查后端服务是否正常运行`,
            showCancel: false
          });
          this.setData({ loading: false });
          return;
        }
        
        try {
          const response = JSON.parse(res.data);
          console.log('✅ 解析后的数据:', response);
          
          if (response.success) {
            let resultData = response;
            
            // 处理显示数据
            if (response.parsed_data) {
              resultData.displayData = response.parsed_data;
            } else {
              resultData.displayData = {
                translation: response.data,
                raw_text: response.data
              };
            }
            
            this.setData({
              result: resultData,
              loading: false
            });
            
            wx.showToast({
              title: '分析完成!',
              icon: 'success'
            });
            
          } else {
            wx.showModal({
              title: '分析失败',
              content: response.error || '未知错误',
              showCancel: false
            });
            this.setData({ loading: false });
          }
          
        } catch (e) {
          console.error('❌ JSON 解析失败', e);
          console.error('无法解析的数据:', res.data);
          
          wx.showModal({
            title: '数据解析错误',
            content: '服务器返回的数据格式不正确\n' + res.data.substring(0, 100),
            showCancel: false
          });
          this.setData({ loading: false });
        }
      },
      
      fail: (err) => {
        console.error('\n========== 上传失败 ==========');
        console.error('错误对象:', err);
        console.error('错误消息:', err.errMsg);
        console.error('===============================\n');
        
        let errorTitle = '网络错误';
        let errorContent = '';
        
        if (err.errMsg.includes('timeout')) {
          errorTitle = '请求超时';
          errorContent = '服务器响应超时，可能原因：\n1. 网络连接不稳定\n2. 后端处理时间过长\n3. Ngrok连接中断';
        } else if (err.errMsg.includes('fail')) {
          errorTitle = '连接失败';
          errorContent = '无法连接到服务器，请检查：\n1. Ngrok是否正在运行\n2. 后端服务是否启动\n3. URL配置是否正确\n\n当前URL:\n' + this.data.SERVER_URL;
        } else {
          errorContent = err.errMsg || '未知网络错误';
        }
        
        wx.showModal({
          title: errorTitle,
          content: errorContent,
          showCancel: true,
          cancelText: '取消',
          confirmText: '重试',
          success: (modalRes) => {
            if (modalRes.confirm) {
              // 用户点击重试
              this.translateAudio();
              return;
            }
          }
        });
        
        this.setData({ loading: false });
      },
      
      complete: () => {
        console.log('📤 上传请求完成');
      }
    });
  },

  onUnload() {
    // 页面卸载时清理
    if (this.recordTimer) {
      clearInterval(this.recordTimer);
    }
    if (this.data.isRecording) {
      recorderManager.stop();
    }
  },

  reset() {
    this.setData({
      audioPath: '',
      result: null,
      loading: false,
      recordDuration: 0,
      recordProgress: 0
    });
    wx.showToast({
      title: '已重置',
      icon: 'success'
    });
  }
});