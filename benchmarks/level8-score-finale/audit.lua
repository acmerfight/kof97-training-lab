-- Count native awards at their issuance. All taps leave the observed value intact.
return function(directory, get_frame)
    local cpu = manager.machine.devices[":maincpu"]
    local memory = cpu.spaces.program
    local awards = assert(io.open(directory .. "/awards.csv", "w"))
    local frames = assert(io.open(directory .. "/combat.csv", "w"))
    awards:write("frame,event,amount,pc,hp,time,phase,op\n")
    frames:write("frame,rush,p1_action,p2_hp,score,p1_stock,p1_max\n")
    local function record(kind, amount, hp)
        awards:write(table.concat({get_frame(), kind, amount, cpu.state.PC.value, hp,
            memory:read_u8(0x10a83a), memory:read_u8(0x10a83e), memory:read_u8(0x108371)}, ","), "\n")
    end
    local taps = {}
    taps[1] = memory:install_read_tap(0x108238, 0x108239, "round_award", function(_, value)
        local pc = cpu.state.PC.value
        if pc >= 0x24c7c and pc <= 0x24c80 then record("round", value, value) end
    end)
    taps[2] = memory:install_write_tap(0x10ed0e, 0x10ed11, "straight_award", function(address, value)
        if address == 0x10ed0e and value == 2 then record("straight", 20000, memory:read_u16(0x108238)) end
    end)
    taps[3] = memory:install_write_tap(0x1081fc, 0x1081ff, "attack_award", function()
        if cpu.state.PC.value == 0x15dc8 then
            local amount = tonumber(string.format("%08x", memory:read_u32(cpu.state.A4.value + 0x104)))
            record("attack", assert(amount), memory:read_u16(0x108238))
        end
    end)
    return {
        frame = function()
            frames:write(table.concat({get_frame(), memory:read_u8(0x1084b0),
                memory:read_u16(0x108172), memory:read_u8(0x108439),
                tonumber(string.format("%08x", memory:read_u32(0x1081fc))),
                memory:read_u8(0x1082e3), (memory:read_u8(0x1081e0) >> 4) & 1}, ","), "\n")
        end,
        close = function()
            for _, tap in ipairs(taps) do tap:remove() end
            frames:close()
            awards:close()
        end
    }
end
