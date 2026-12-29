$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Speech
New-Item -ItemType Directory -Force samples | Out-Null
$sentences=@('家具厂的老板娘今天要去仓库验货','附近的家具城周末照常营业','丈夫经常出差到外地谈业务','工厂里刚刚换了一批新机器','这家店主要销售实木家具','明天上午十点去车站接客户','物流公司的货车已经到达仓库','请把订单上的收货地址再核对一遍','我在家看店他去工厂上班','这批材料还没有通过质量检查','车间主任让大家注意生产安全','售后服务中心正在处理退货申请')
$sentences | Set-Content samples/refs.txt -Encoding utf8
$v=New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    foreach($voice in 'Microsoft Huihui Desktop','Microsoft Kangkang','Microsoft Yaoyao') {
        $v.SelectVoice($voice)
        $i=0
        foreach($t in $sentences){
            $v.SetOutputToWaveFile("$PWD\samples\$voice-$i.wav")
            $v.Speak($t)
            $v.SetOutputToNull()
            $i++
        }
    }
} finally { $v.Dispose() }