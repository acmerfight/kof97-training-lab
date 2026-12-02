-- The controller receives only delayed observations. It commits to a whole input
-- pattern, including its facing, and cannot replace a pattern after seeing a hit.
local DELAY = 14
local groups = {
    rekka="flower", flower="flower", flowerA="flower", shortRekka="flower",
    staggerRekka="flower", kot="rush", kotB="rush", oni="upper", oniA="upper",
    fire="wave", waveC="wave", fireCover="wave", grabPunish="throw", grab="throw",
    heavyConfirm="heavy", punchFlower="heavy", long1="heavy", pressure="heavy",
    dreamSuper="heavy", native11a="low", native11b="low", native11c="low", lowSuper="low", lowFlower="low", touch="low", jumpLink="jump", hopHeavy="jump",
    jumpPunish="jump", lateJump="jump", hop="jump", crossConfirm="cross", cross="cross", sureSuper="super",
    flame="freeze", pokeC="heavy", pokeB="kick", closeKick="kick", cd="blow"
}
return function(config, patterns, log)
    local initial = config
    local history, offset, left, steps = {}, 1, 0, nil
    local heavy, missed_at = nil, -1000
    local last_decision, turn, sequence = -1000, 0, 0
    local last_group, streak, mask = nil, 0, 0
    return function(frame, observed)
        history[frame] = observed
        local sample = history[frame - DELAY]
        history[frame - DELAY - 1] = nil
        if sample then
            local in_heavy = sample.opp >= 0x62 and sample.opp <= 0x73
            if in_heavy and not heavy then heavy={hp=sample.hp1, clean=true} end
            if heavy then
                if sample.hp1~=heavy.hp or (sample.selfa>=0x1d and sample.selfa<=0x1f) or sample.selfa>=0x100 then
                    heavy.clean=false
                end
                if not in_heavy then
                    if heavy.clean and sample.opp<0x1d then missed_at=frame-DELAY end
                    heavy=nil
                end
            end
        end
        if left == 0 and (not steps or offset > #steps) then
            if not sample or frame - last_decision < DELAY then return 0 end
            turn = turn + 1
            config = initial
            for _, phase in ipairs(initial.phases or {}) do
                if frame - DELAY >= phase.at then config = phase.plan end
            end
            local dist = math.abs(sample.x - sample.ox)
            local roll = sample.opp >= 0x33 and sample.opp <= 0x35
            local guard = sample.opp >= 0x1d and sample.opp <= 0x1f
            local hit = sample.rush > 0 and sample.opp >= 0x100
            local safe = sample.oy > 8 or roll or dist > config.far or hit
            local name, reason
            if config.confirmRoute and hit and sample.stock>0 and (sample.active or not config.bank)
                and (sample.selfa==0x50 or sample.selfa==0x58 or sample.selfa==0x62) and dist<74 then
                name, reason="dreamSuper","confirmed-chain"
            elseif config.finish and sample.hp2 <= config.finish and sample.active and sample.stock>0 and dist<=config.reach then
                name, reason = "sureSuper", roll and "roll-super" or hit and "hit" or "max-finish"
            elseif config.finish and sample.hp2 <= config.finish and sample.stock>=2 and not sample.active then
                name, reason = "max", "activate"
            elseif config.finish and sample.hp2 <= config.finish and sample.active and dist>config.reach then
                name, reason = "dash", "close-for-finish"
            elseif config.finish and sample.hp2<=config.finish and sample.stock==1 and not sample.active and config.saveLast and turn%3~=0 then
                name, reason = dist>config.near and "dash" or "waitGuard", "wait-for-opening"
            elseif config.bank and sample.stock >= 2 and not sample.active and safe then
                name, reason = "max", "activate"
            elseif sample.stock > 0 and (sample.active or not config.bank)
                and dist < config.reach and (hit or roll or (sample.hp2 < 29 and turn % 2 == 0)) then
                name, reason = config.super, hit and "hit" or roll and "roll-super" or "finish"
            elseif (config.whiff or config.finish) and frame-DELAY-missed_at<=10 and dist<config.near then
                name, reason = config.punish, "whiff"
            elseif roll and dist < config.near then
                name, reason = config.punish, "roll"
            elseif sample.oy > 10 and dist < config.anti then
                name, reason = config.air, "air"
            elseif guard and dist < config.grab and turn % 2 == 0 then
                name, reason = "grabPunish", "guard"
            elseif dist > config.far then
                name, reason = turn % config.period == 0 and config.wave or config.travel, "space"
            else
                sequence = sequence + 1
                name, reason = config.seq[(sequence - 1) % #config.seq + 1], "pressure"
            end
            local group = groups[name]
            if group and group == last_group and streak >= config.limit then
                name = groups[config.other] ~= group and config.other or "pokeB"
                if groups[name] == group then name = "kot" end
                group, reason = groups[name], "vary"
            end
            if group then
                streak = group == last_group and streak + 1 or 1
                last_group = group
            end
            local right = sample.x <= sample.ox
            steps = assert(patterns[(right and "R" or "L") .. name],name)
            offset, last_decision = 1, frame
            if log then log(frame, frame-DELAY, reason, name, group or "", streak, sample) end
        end
        if left == 0 then
            local part = steps[offset]
            mask, left, offset = part[1], math.max(2,part[2]), offset+1
        end
        left = left - 1
        return mask
    end
end
