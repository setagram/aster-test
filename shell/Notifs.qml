pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Services.Notifications

// Aster сам становится демоном уведомлений (mako/dunst нужно выключить)
Singleton {
    id: root
    property var items: []   // все (новые сверху)
    property var popups: []  // тосты (макс. 3)

    function drop(n) {
        items = items.filter(x => x !== n)
        popups = popups.filter(x => x !== n)
    }
    function hidePopup(n) { popups = popups.filter(x => x !== n) }
    function clearAll() { items.slice().forEach(n => n.dismiss()) }

    NotificationServer {
        keepOnReload: true
        bodySupported: true
        imageSupported: true
        actionsSupported: true
        onNotification: n => {
            console.log("aster: notification from", n.appName, "-", n.summary)
            n.tracked = true
            n.closed.connect(() => root.drop(n))
            root.items = [n, ...root.items]
            if (!Ui.open) root.popups = [n, ...root.popups].slice(0, 3)
        }
    }
}
