/*
    Écran de déverrouillage AetherOS : la carte de verre (ChampVerrou.qml) à la place du champ de KDE.
    Repris de MainBlock.qml de plasma-desktop 6.8 (desktoppackage/contents/lockscreen), dont il garde
    l'interface : c'est LockScreenUi.qml de KDE, intact, qui dialogue avec le système.

    SPDX-FileCopyrightText: 2016 David Edmundson <davidedmundson@kde.org>
    SPDX-License-Identifier: LGPL-2.0-or-later
*/

import QtQuick
import QtQuick.Layouts

import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami
import org.kde.kscreenlocker as ScreenLocker

import org.kde.breeze.components

SessionManagementScreen {
    id: sessionManager

    property alias passwordInputVisible: passwordBox.visible
    readonly property alias mainPasswordBox: passwordBox
    property bool lockScreenUiVisible: false
    property alias showPassword: passwordBox.showPassword

    // la position à garder visible quand le clavier à l'écran est ouvert
    property int visibleBoundary: mapFromItem(passwordBox, 0, 0).y
    onHeightChanged: visibleBoundary = mapFromItem(passwordBox, 0, 0).y + passwordBox.height + Kirigami.Units.smallSpacing

    signal passwordResult(string password)

    onUserSelected: passwordBox.forceActiveFocus(Qt.TabFocusReason)

    function startLogin() {
        const password = passwordBox.text
        passwordBox.showPassword = false;
        passwordBox.verifie = true;
        delaiVerdict.restart();
        passwordResult(password);
    }

    ChampVerrou {
        id: passwordBox
        Layout.fillWidth: true
        Layout.preferredHeight: implicitHeight
        Layout.minimumWidth: Math.min(320, sessionManager.width - 2 * Kirigami.Units.gridUnit)
        text: PasswordSync.password
        focus: true
        // code à chiffres : longueur notée à la création du compte (0 : champ classique)
        chiffres: typeof config !== "undefined" && config && typeof config.codeChiffres === "number" ? config.codeChiffres : 0

        onAccepted: {
            if (sessionManager.lockScreenUiVisible) {
                sessionManager.startLogin();
            }
        }

        Connections {
            target: root
            function onClearPassword() {
                passwordBox.verifie = false;
                passwordBox.forceActiveFocus()
                passwordBox.text = "";
                passwordBox.text = Qt.binding(() => PasswordSync.password);
            }
            function onNotificationRepeated() {
                sessionManager.playHighlightAnimation();
            }
        }
        Connections {
            target: authenticator
            function onFailed(kind) {
                if (kind != 0) {
                    return;
                }
                passwordBox.verifie = false;
                passwordBox.erreur = true;
            }
            function onSucceeded() {
                passwordBox.verifie = false;
                passwordBox.bienvenue = true;
            }
        }
        // sans verdict (PAM muet), on rend la main plutôt que de rester sur « Vérification… »
        Timer { id: delaiVerdict; interval: 15000; onTriggered: { passwordBox.verifie = false; passwordBox.forceActiveFocus() } }
        // le même mot de passe sur tous les écrans
        Binding {
            target: PasswordSync
            property: "password"
            value: passwordBox.text
        }
    }

    component FailableLabel : PlasmaComponents3.Label {
        id: _failableLabel
        required property int kind
        required property string label

        visible: authenticator.authenticatorTypes & kind
        text: label
        textFormat: Text.PlainText
        horizontalAlignment: Text.AlignHCenter
        Layout.fillWidth: true

        RejectPasswordAnimation {
            id: _rejectAnimation
            target: _failableLabel
            onFinished: _timer.restart()
        }

        Connections {
            target: authenticator
            function onNoninteractiveError(kind, authenticator) {
                if (kind & _failableLabel.kind) {
                    _failableLabel.text = Qt.binding(() => authenticator.errorMessage)
                    _rejectAnimation.start()
                }
            }
        }
        Timer {
            id: _timer
            interval: Kirigami.Units.humanMoment
            onTriggered: {
                _failableLabel.text = Qt.binding(() => _failableLabel.label)
            }
        }
    }

    FailableLabel {
        kind: ScreenLocker.Authenticator.Fingerprint
        label: i18ndc("plasma_shell_org.kde.plasma.desktop", "@info:usagetip", "(or scan your fingerprint on the reader)")
    }
    FailableLabel {
        kind: ScreenLocker.Authenticator.Smartcard
        label: i18ndc("plasma_shell_org.kde.plasma.desktop", "@info:usagetip", "(or scan your smartcard)")
    }
}
