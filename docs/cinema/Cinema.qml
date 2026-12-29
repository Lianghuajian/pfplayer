import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

// Standalone visual reference. The production QWidget version uses mpv and LocalSummary.
ApplicationWindow {
    id: root
    visible: true
    flags: Qt.Window | Qt.FramelessWindowHint
    width: 1280; height: 720
    minimumWidth: 850; minimumHeight: 460
    color: "#0c0f14"
    title: "东邪西毒.mkv"
    property color accent: "#ff8a00"
    property color ai: "#38bdf8"
    property color edge: "#1fffffff"
    property int section: -1
    property bool overlay: false
    property bool running: false
    property bool awake: true
    property real seconds: 807
    property real duration: 5601
    property real speed: 1
    property var chapters: [
        [0,"一封来信，行者动身前往渡口"], [795,"风沙封路，行者坚持独自送信"],
        [1080,"相约渡口，故人各奔东西"],[2280,"夜宿客栈，往事渐渐明朗"],
        [3510,"久别重逢，她仍在等待"],[4791,"天亮前的最后一次告别"]]
    property var transcript: [[795,"你真的要一个人去吗？"],[802,"那封信还在你手里吧。"],
        [806,"我答应过她，入冬之前把信送到。"],[812,"这么大的风，路上的脚印早就没了。"],
        [819,"沿着河床往西走，就能找到那座桥。"],[828,"要是桥也不在了呢？"],
        [837,"那就等水退了再走。"],[850,"你还真是一点都没变。"]]
    function stamp(x) {
        const two = n => Math.floor(n).toString().padStart(2,"0")
        return (x>=3600 ? two(x/3600)+":" : "")+two(x/60%60)+":"+two(x%60)
    }
    function toggle(i) { section=section===i ? -1 : i; wake() }
    function wake() { awake=true; idle.restart() }
    function full() { visibility===Window.FullScreen ? showNormal() : showFullScreen() }
    signal command(string name)
    Timer { interval: 100; running: root.running; repeat: true
        onTriggered: { root.seconds=Math.min(root.duration,root.seconds+root.speed/10); if(root.seconds>=root.duration) root.running=false }
    }
    Timer { id: idle; interval: 3000; running:true
        onTriggered: root.awake=hoverDock.hovered || hoverTop.hovered || scrub.pressed
    }
    HoverHandler { onPointChanged: root.wake() }
    Shortcut { sequence:"Space"; enabled: !search.activeFocus; onActivated: root.running=!root.running }
    Shortcut { sequence:"Esc"; onActivated: root.showNormal() }
    component Keycap: Button {
        id: key
        property bool aiKey: false
        property bool selected: false
        implicitWidth: aiKey ? 110 : 34
        implicitHeight: 34
        background: Rectangle {
            radius: height/2
            color: key.aiKey ? (key.selected ? "#5538bdf8" : key.hovered ? "#3938bdf8" : "#1f38bdf8") :
                key.hovered ? (key.text==="×" ? "#e81123" : "#21ffffff") : "transparent"
            border.color: key.aiKey ? (key.selected ? root.ai : "#5938bdf8") : "transparent"
            Behavior on color { ColorAnimation { duration: 120 } }
        }
        contentItem: Text { text:key.text; font.pixelSize:key.aiKey ? 13 : 16
            color:key.aiKey ? "#cbf1ff":"#f8fafc"; horizontalAlignment:Text.AlignHCenter; verticalAlignment:Text.AlignVCenter }
    }
    Image {
        width: root.width-(root.overlay ? 0 : pane.width); height:root.height
        source:"desert.png"; fillMode:Image.PreserveAspectCrop; clip:true
        TapHandler { onTapped:root.running=!root.running; onDoubleTapped:root.full() }
    }
    Rectangle {
        id:top; width:parent.width; height:44
        opacity: root.awake ? 1:0; enabled:opacity>0
        Behavior on opacity { NumberAnimation { duration:230 } }
        gradient:Gradient { GradientStop { position:0; color:"#99000000" } GradientStop { position:1; color:"transparent" } }
        HoverHandler { id:hoverTop }
        DragHandler { target:null; onActiveChanged:if(active) root.startSystemMove() }
        RowLayout {
            anchors.fill:parent; anchors.leftMargin:24; anchors.rightMargin:12
            Text { text:"▤   "+root.title; color:"#f8fafc"; font.pixelSize:13; Layout.fillWidth:true }
            Keycap { text:"⌖"; onClicked:root.flags=root.flags ^ Qt.WindowStaysOnTopHint }
            Keycap { text:"−"; onClicked:root.showMinimized() }
            Keycap { text:"□"; onClicked:root.visibility===Window.Maximized?root.showNormal():root.showMaximized() }
            Keycap { text:"×"; onClicked:root.close() }
        }
    }
    Rectangle {
        id:dock
        width:Math.min(1280,root.width-pane.width-48); height:80
        x:(root.width-pane.width-width)/2; y:root.height-height-20
        radius:12; color:"#d914161a"; border.color:root.edge
        opacity:root.awake ? 1:0; enabled:opacity>0
        Behavior on opacity { NumberAnimation { duration:240 } }
        HoverHandler { id:hoverDock }
        property bool compact:width<760
        Item {
            id:track; x:22; y:4; width:parent.width-44; height:24
            property real fraction:root.seconds/root.duration
            property real cursor:Math.max(0,Math.min(1,scrub.mouseX/width))
            property string chapter: {
                for (const c of root.chapters) if(Math.abs(c[0]/root.duration-cursor)*width<10) return c[1]
                return ""
            }
            Rectangle {
                width:parent.width; height:scrub.containsMouse || scrub.pressed ? 6:4
                anchors.verticalCenter:parent.verticalCenter; radius:3; color:"#38ffffff"
                Behavior on height { NumberAnimation { duration:130 } }
                Rectangle { width:parent.width*.32; height:parent.height; color:"#57ffffff"; radius:3 }
                Rectangle { width:parent.width*track.fraction; height:parent.height; radius:3; color:root.accent }
                Repeater { model:root.chapters
                    Rectangle { required property var modelData; width:7; height:7; radius:4
                        x:track.width*modelData[0]/root.duration-3; anchors.verticalCenter:parent.verticalCenter
                        color:"#83deff"; border.color:"#131e28" }
                }
                Rectangle { width:scrub.pressed?22:18; height:width; radius:width/2; color:"#49ff8a00"
                    x:parent.width*track.fraction-width/2; anchors.verticalCenter:parent.verticalCenter
                    Rectangle { anchors.centerIn:parent; width:12; height:12; radius:6; color:root.accent }
                }
            }
            Rectangle {
                visible:scrub.containsMouse || scrub.pressed
                width:210; height:track.chapter ? 156 : 132; radius:10
                color:"#eb14161a"; border.color:root.edge; y:-height-14
                x:Math.max(0,Math.min(track.width-width,scrub.mouseX-width/2))
                Column { anchors.centerIn:parent; spacing:5
                    Text { visible:!!track.chapter; text:track.chapter; color:root.ai; font.pixelSize:12 }
                    Image { source:"desert.png"; width:180; height:100 }
                    Text { anchors.horizontalCenter:parent.horizontalCenter; color:"white"; font.family:"monospace"; text:root.stamp(track.cursor*root.duration) }
                }
            }
            MouseArea { id:scrub; anchors.fill:parent; hoverEnabled:true
                onPressed:root.seconds=track.cursor*root.duration
                onPositionChanged:if(pressed)root.seconds=track.cursor*root.duration
            }
        }
        RowLayout {
            x:14; width:parent.width-28; height:46; y:27; spacing:dock.compact ? 1:7
            Keycap {text:"◀|"; onClicked:root.command("previous")}
            Keycap {text:root.running?"Ⅱ":"▶"; implicitWidth:40; implicitHeight:40
                background:Rectangle { radius:20;color:parent.hovered?root.accent:"#26ffffff";border.color:root.edge }
                onClicked:root.running=!root.running }
            Keycap {text:"|▶"; onClicked:root.command("next")}
            RowLayout {
                spacing:0
                HoverHandler {id:audioHover}
                Keycap {text:volume.value?"◖))":"×";onClicked:volume.value=volume.value?0:.5}
                Slider {id:volume;value:.5;clip:true;Layout.preferredWidth:audioHover.hovered && !dock.compact ? 82:0
                    palette.highlight:root.accent; Behavior on Layout.preferredWidth { NumberAnimation {duration:170} } }
            }
            Text {visible:!dock.compact; text:root.stamp(root.seconds)+" / "+root.stamp(root.duration)
                font.family:"monospace";font.pixelSize:12;color:"#f8fafc"}
            Item {Layout.fillWidth:true}
            Keycap {text:root.speed.toFixed(1)+"x";implicitWidth:48;onClicked:root.speed=root.speed>=8?1:root.speed+.5}
            Keycap {aiKey:true;selected:root.section===0;text:dock.compact?"字幕":"▤  全文字幕";implicitWidth:dock.compact?54:110;onClicked:root.toggle(0)}
            Keycap {aiKey:true;selected:root.section===1;text:dock.compact?"总结":"✦  内容总结";implicitWidth:dock.compact?54:110;onClicked:root.toggle(1)}
            Rectangle {implicitWidth:1;implicitHeight:20;color:root.edge}
            Keycap {text:"▣";onClicked:root.command("pip")}
            Keycap {text:"⚙";onClicked:root.command("settings")}
            Keycap {text:"⛶";onClicked:root.full()}
        }
    }
    Rectangle {
        id:pane; anchors.right:parent.right; y:44; height:parent.height-44
        width:root.section>=0?340:0; clip:true; color:"#f614161a";radius:12;border.color:root.edge
        Behavior on width { NumberAnimation { duration:230; easing.type:Easing.OutCubic } }
        ColumnLayout {
            x:12; y:12; width:316; height:pane.height-24;spacing:10
            RowLayout {
                spacing:3
                Repeater {model:["AI 全文字幕","AI 内容总结"]
                    Keycap {required property int index;required property string modelData
                        aiKey:true;selected:root.section===index;implicitWidth:97;text:modelData;onClicked:root.section=index}
                }
                Item {Layout.fillWidth:true}
                Keycap {text:"◧";onClicked:root.overlay=!root.overlay}
                Keycap {text:"⇩";onClicked:root.command("export")}
                Keycap {text:"×";onClicked:root.section=-1}
            }
            TextField {id:search;visible:root.section===0;Layout.fillWidth:true;placeholderText:"搜索台词…";color:"white";placeholderTextColor:"#94a3b8"
                background:Rectangle {radius:8;color:"#222832";border.color:root.edge}}
            Rectangle {visible:root.section===1; Layout.fillWidth:true;implicitHeight:116;color:"#1c2a39";radius:10;border.color:"#2d435b"
                Text {anchors.fill:parent;anchors.margins:12;wrapMode:Text.Wrap;color:"#f8fafc";font.pixelSize:14;lineHeight:1.35
                    text:"受故人所托，行者要在入冬前穿越大漠送信。风沙封住了山口，他决定沿干涸的河床向西，去赴一场迟来的约定。"}}
            Text {text:root.section===1?"章节大纲":"时间轴";color:root.ai;font.pixelSize:13}
            ListView {
                id:rows; Layout.fillWidth:true;Layout.fillHeight:true;clip:true;spacing:6
                model:root.section===1?root.chapters:root.transcript.filter(x=>x[1].includes(search.text))
                currentIndex:{let i=-1;for(const v of model || [])if(v[0]<=root.seconds)i++;return i}
                onCurrentIndexChanged:if(currentIndex>=0)positionViewAtIndex(currentIndex,ListView.Center)
                delegate: Rectangle {
                    required property int index;required property var modelData
                    width:rows.width;height:70;radius:9;color:ListView.isCurrentItem?"#193847":"#20232a"
                    Column {x:12;y:10;spacing:7
                        Text {color:"#7dd3fc";font.family:"monospace";font.pixelSize:12
                            text:root.stamp(modelData[0])+(root.section===1?" – "+root.stamp(root.chapters[index+1]?.[0]??root.duration):"")}
                        Text {text:modelData[1];color:"#f8fafc";font.pixelSize:13}
                    }
                    TapHandler {onTapped:root.seconds=modelData[0]}
                }
            }
        }
    }
}