-- Aster shell для Hyprland (Lua-конфиг). Подключи в hyprland.lua:  require("aster")
-- (положи файл рядом: ~/.config/hypr/aster.lua)
local mainMod = _G.mainMod or "SUPER"

hl.on("hyprland.start", function()
  hl.exec_cmd("qs -c aster")
end)

hl.bind(mainMod .. " + SPACE", hl.dsp.exec_cmd("qs -c aster ipc call aster launcher"))
hl.bind(mainMod .. " + A", hl.dsp.exec_cmd("qs -c aster ipc call aster hub"))
hl.bind(mainMod .. " + L", hl.dsp.exec_cmd("qs -c aster ipc call lock activate"), { locked = true })

-- Размытие под доком/панелью. ignore_alpha нужен, иначе заблюрится весь прозрачный оверлей.
hl.layer_rule({
  name = "aster-blur",
  match = { namespace = "aster-.*" },
  blur = true,
  ignore_alpha = 0.3,
})

-- Страховка для lock: если Aster упадёт во время блокировки, можно перезапустить его и разблокировать.
-- (название опции не проверено по документации — если Hyprland ругнётся, удали эти строки)
hl.config({ misc = { allow_session_lock_restore = true } })
