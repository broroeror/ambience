import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Effects

// The selected scene's options (shown in a room's side panel): Static or Dynamic, speed,
// brightness, and Play. The controls are choices for the NEXT Play, so they don't follow
// the bridge; they reset only when a different scene is selected.
ColumnLayout {
    id: panel
    readonly property var scene: backend.scene
    spacing: 18
    property bool dynamicMode: false
    readonly property string sceneId: scene.id || ""
    onSceneIdChanged: {
        dynamicMode = scene.playing === "dynamic_palette"
        speedSlider.value = scene.speed ?? 0.6
        briSlider.value = scene.brightness ?? 100
    }

    Item {
        Layout.fillWidth: true; Layout.preferredHeight: 150
        Glow { anchors.fill: parent; topRadius: 16; bottomRadius: 16; colors: panel.scene.glow || []; visible: !panel.scene.photo }
        Image {
            id: bigPhoto
            anchors.fill: parent; visible: false
            source: panel.scene.photo || ""; fillMode: Image.PreserveAspectCrop; sourceSize.width: 700; asynchronous: true
        }
        Item { id: bigMask; anchors.fill: parent; visible: false; layer.enabled: true; Rectangle { anchors.fill: parent; radius: 16 } }
        MultiEffect { anchors.fill: parent; visible: !!panel.scene.photo; source: bigPhoto; maskEnabled: true; maskSource: bigMask }
    }
    ColumnLayout {
        spacing: 4
        Label { text: panel.scene.name || ""; color: Theme.text; font.pixelSize: 22; font.weight: Font.ExtraBold; elide: Text.ElideRight; Layout.fillWidth: true }
        Label {
            text: panel.scene.effect ? "Effect · " + panel.scene.effect
                : ((panel.scene.glow || []).length) + ((panel.scene.glow || []).length === 1 ? " colour" : " colours")
            color: Theme.muted
        }
    }
    RowLayout {   // Static | Dynamic
        Layout.fillWidth: true
        visible: !!panel.scene.dynamic
        spacing: 4
        Repeater {
            model: [[false, "Static"], [true, "Dynamic"]]
            delegate: Button {
                required property var modelData
                Layout.fillWidth: true; implicitHeight: 40
                readonly property bool on: panel.dynamicMode === modelData[0]
                onClicked: panel.dynamicMode = modelData[0]
                contentItem: Label { text: modelData[1]; color: parent.on ? Theme.text : Theme.mutedNav; font.weight: parent.on ? Font.ExtraBold : Font.Bold; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                background: Rectangle { radius: 9; color: parent.on ? Theme.lineStrong : Theme.well }
            }
        }
    }
    ColumnLayout {
        Layout.fillWidth: true
        visible: panel.dynamicMode && !!panel.scene.dynamic
        spacing: 6
        RowLayout {
            Label { text: "Speed"; color: Theme.muted; Layout.fillWidth: true }
            Label { text: speedSlider.value < 0.34 ? "Slow drift" : speedSlider.value < 0.67 ? "Gentle" : "Lively"; color: Theme.textSoft }
        }
        AmberSlider { id: speedSlider; Layout.fillWidth: true; from: 0; to: 1; follow: false }
    }
    ColumnLayout {
        Layout.fillWidth: true
        spacing: 6
        RowLayout {
            Label { text: "Brightness"; color: Theme.muted; Layout.fillWidth: true }
            Label { text: Math.round(briSlider.value) + "%"; color: Theme.text }
        }
        AmberSlider { id: briSlider; Layout.fillWidth: true; follow: false }
    }
    Item { Layout.fillHeight: true }
    Button {
        id: play
        Layout.fillWidth: true; implicitHeight: 48
        text: panel.dynamicMode && !!panel.scene.dynamic ? "Play dynamic" : "Play"
        onClicked: backend.playScene(panel.scene.id, panel.dynamicMode && !!panel.scene.dynamic, speedSlider.value, briSlider.value)
        contentItem: Label { text: play.text; color: Theme.accentInk; font.weight: Font.ExtraBold; font.pixelSize: 15; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
        background: Rectangle { radius: 24; color: play.down ? Qt.darker(Theme.accent, 1.15) : Theme.accent }
    }
}
