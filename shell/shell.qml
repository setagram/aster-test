//@ pragma UseQApplication
import Quickshell
import Quickshell.Io

// Aster shell — точка входа. Запуск: qs -c aster
ShellRoot {
    Dock { }
    Toasts { }
    Lock { }
    LazyLoader {
        active: Ui.open
        Hub { }
    }

    // qs -c aster ipc call aster hub | launcher | close
    IpcHandler {
        target: "aster"
        function hub(): void { Ui.toggle("hub") }
        function launcher(): void { Ui.toggle("launcher") }
        function close(): void { Ui.close() }
    }
}
