local machine = manager.machine
local cpu=machine.devices[":maincpu"]
local mem=cpu.spaces.program
local out=assert(io.open(os.getenv("TAP_OUT"),"w"))
local f=0
subscription=emu.add_machine_frame_notifier(function()
    f=f+1
    if f==5 then
        bucket_hook=mem:install_write_tap(0x108472,0x108473,"p2_distance",function(addr,v,mask)
            local own=cpu.state.A4.value
            local opp=cpu.state.A3.value
            local table_addr=cpu.state.A5.value+0x6cca
            out:write(string.format("%06x,%d,%d,%d,%08x,%d\n",cpu.state.PC.value,f,mem:read_u16(own+0x18),mem:read_u16(opp+0x18),
                mem:read_u32(table_addr),cpu.state.D0.value & 255))
        end)
    end
    if f==300 then out:close();machine:exit() end
end)
