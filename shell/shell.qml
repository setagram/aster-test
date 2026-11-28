//@ pragma UseQApplication
import Quickshell
import Quickshell.Io

// Aster shell — точка входа. Запуск: qs -c aster
ShellRoot {
    Dock { }
    Toasts { }
    Lock { }
    LazyLoader {
        active: State.open
        Hub { }
    }

    // qs -c aster ipc call aster hub | launcher | close
    IpcHandler {
        target: "aster"
        function hub(): void { State.toggle("hub") }
        function launcher(): void { State.toggle("launcher") }
        function close(): void { State.close() }
    }
}
