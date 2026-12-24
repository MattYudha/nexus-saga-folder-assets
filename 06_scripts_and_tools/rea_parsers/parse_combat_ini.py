#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
parse_combat_ini.py — FASE 1: bedah angka combat LostSaga Rebirth dari `.ini` + `.lua`.

Sumber (semua sudah terekstrak, lihat docs/research §10):
  <rs>/config/sp2_char.ini            [combo] [auto_target] [hp_gauge] [animation] [common] [characterN]
  <rs>/config/mercenary/NNN/NNN_skill.ini     -> [skillN]  (motion, gauge, delay, combo chain)
  <rs>/config/mercenary/NNN/NNN_attack.ini    -> [attributeID] (damage, push/blow, range, guard/break)
  <rs>/config/mercenary/NNN/NNN_buff.ini      -> [buffN]
  <rs>/config/mercenary/NNN/NNN_item.ini      -> equip_mesh / collision_mesh / camera
  <rs>/config/mercenary/NNN/NNN_growth.ini    -> [growth_infoN]
  <rs>/config/sp2_skill.ini, sp2_attack_attribute.ini   -> daftar mercenary yang benar-benar ada
  <rs>/scripts/*.lua                        -> state machine skill runtime

JOIN PENTING (OBSERVED):
  `attack_typeK = ID` di `_skill.ini`  ->  `[attributeID]` di `_attack.ini`.
  Itu satu-satunya jembatan antara "skill" dan "angka per-hit".

Pemakaian:
  python -I parsers/parse_combat_ini.py                       # sampel 001..005
  python -I parsers/parse_combat_ini.py --merc 001 007 926
  python -I parsers/parse_combat_ini.py --by-ref --limit 20
  python -I parsers/parse_combat_ini.py --all
"""

import argparse
import csv
import json
import os
import re
import sys
from collections import OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lsini import IniFile, read_text            # noqa: E402
from lsmodel import read_model_cfg, ModelIndex  # noqa: E402

SCHEMA = "nexus.combat.v1"

DEF_RS = r"C:\Users\US3R\rea-work\extracted\rs"
DEF_MAP = r"C:\Users\US3R\rea-work\extracted\map"
DEF_OUT = r"C:\Users\US3R\rea-work\parsed\combat"
DEF_MERC = ["001", "002", "003", "004", "005"]

# ------------------------------------------------------------------ util


def suffixed(d, prefix):
    """`prefix<N>` -> [vN...] terurut numerik.

    WAJIB cek startswith: tanpa itu, `k[len(prefix):]` bisa kebetulan berupa
    digit pada key yang panjangnya sama tapi beda kata — OBSERVED nyata:
    `flame_angle1` (11 char, sama panjang dengan `attack_type`) pernah ikut
    terhitung sebagai anggota combo, dan `target_buff1` (11 char) sama.
    """
    out = []
    lp = len(prefix)
    for k, v in d.items():
        if not k.startswith(prefix):
            continue
        tail = k[lp:]
        if tail.isdigit():
            out.append((int(tail), v))
    out.sort()
    return [v for _, v in out]


def suffixed_tag(d, prefix, tag):
    """`prefix<N>_<tag>` -> [vN...] terurut numerik (mis. attack_type1_resist)."""
    out = []
    lp = len(prefix)
    for k, v in d.items():
        if not k.startswith(prefix):
            continue
        mid = k[lp:]
        if "_" not in mid:
            continue
        num, t = mid.split("_", 1)
        if t == tag and num.isdigit():
            out.append((int(num), v))
    out.sort()
    return [v for _, v in out]


def pick(d, *keys):
    """Ambil beberapa kunci sekaligus; kunci yang absen tidak masuk output."""
    r = OrderedDict()
    for k in keys:
        if k in d:
            r[k] = d[k]
    return r


def note(ini, sec, key):
    return ini.note(sec, key)


def first_true(d, *keys):
    for k in keys:
        if k in d:
            return d[k]
    return None


# ------------------------------------------------------------------ global


GLOBAL_SECTIONS = ("combo", "auto_target", "hp_gauge", "animation", "getup_refresh")

# kunci [common] sp2_char.ini yang menjelaskan rumus combat (OBSERVED dari komentar Korea)
COMMON_COMBAT_KEYS = (
    "hit_delay", "hit_stun", "stun_rate", "down_stun", "damage_rate",
    "wound_rate", "push_rate", "blow_rate", "air_launch_rate",
    "bound_gravity", "defense_rate", "guard_break_rate",
    "cancel_buff", "counter", "shake_camera", "kill_shake_camera",
)


def load_global(rs_root, want_characters=True, idx=None):
    p = os.path.join(rs_root, "config", "sp2_char.ini")
    if not os.path.isfile(p):
        return {"path": p, "exists": False}
    f = IniFile(p)
    out = OrderedDict()
    out["path"] = f.path
    out["meta"] = f.meta()
    out["banner_by_section"] = f.banner
    for s in GLOBAL_SECTIONS:
        if s in f.sections:
            out[s] = dict(f.sections[s])
            out[s + "_notes"] = {k: f.note(s, k) for k in f.sections[s] if f.note(s, k)}
    if "common" in f.sections:
        c = f.sections["common"]
        out["common"] = dict(c)
        out["common_notes"] = {k: f.note("common", k) for k in c if f.note("common", k)}
    out["disabled_keys"] = [list(x) for x in f.disabled]
    out["duplicate_keys"] = [list(x) for x in f.dups]

    if want_characters:
        chars = OrderedDict()
        for s in f.order:
            if not s.startswith("character"):
                continue
            d = f.sections[s]
            chars[s] = OrderedDict(
                name=d.get("Name"),
                race_type=d.get("race_type"),
                male=d.get("male"),
                model_file=d.get("model_file"),
                model=(resolve_character_model(rs_root, idx, d.get("model_file"))
                       if idx else None),
                default_collision_mesh=d.get("default_collision_mesh"),
                wounded_collision_mesh=d.get("wounded_collision_mesh"),
                normal_attack=[d.get("normal_attack0%d" % i) for i in (1, 2, 3)],
                normal_attack_end=[d.get("normal_attack0%d_end_animation" % i) for i in (1, 2, 3)],
                dash_animation=d.get("dash_animation"),
                dash_attack=d.get("dash_attack"),
                jump_attack=d.get("jump_attack"),
                ani_defense=d.get("ani_defense"),
                ani_defense_wounded=d.get("ani_defense_wounded"),
                stats=pick(d, "strength", "dexterity", "intelligence", "vitality"),
                move=pick(d, "move_accel_speed", "rotate_speed"),
                priority=pick(d, "priority_defense", "priority_dash", "priority_jump",
                              "priority_getup", "priority_wounded", "priority_delay",
                              "priority_run", "priority_attack", "priority_extend_attack"),
            )
        out["characters"] = chars
    return out


def _model_cfg_path(rs_root, model_file):
    """`model_file` relatif terhadap `resource/model/`, BUKAN root arsip (OBSERVED).

    `animodel/sp2_human_man.txt` -> `extracted/rs/resource/model/animodel/sp2_human_man.txt`.
    Dicoba berurutan supaya tetap toleran kalau ada rujukan yang sudah penuh.
    """
    if not model_file:
        return None
    rel = str(model_file).replace("/", os.sep)
    for pref in (os.path.join("resource", "model"), "resource", "", "."):
        p = os.path.join(rs_root, pref, rel) if pref else os.path.join(rs_root, rel)
        if os.path.isfile(p):
            return p
    return None


def resolve_character_model(rs_root, idx, model_file):
    """`model_file` (mis. `animodel/sp2_human_man.txt`) -> #MODEL_CFG ter-resolve.

    Ini satu-satunya jalur dari mercenary ke `.skl` / `.msh`: config mercenary
    TIDAK pernah menyebut skeleton/mesh secara langsung (OBSERVED: 0 referensi
    `.skl`/`.msh` di seluruh `config/mercenary/`).
    """
    if not model_file:
        return None
    p = _model_cfg_path(rs_root, model_file)
    if p is None:
        return OrderedDict(path=str(model_file), exists=False, tried="resource/model|resource|root")
    m = read_model_cfg(p)
    out = OrderedDict()
    out["path"] = m["path"]
    out["bytes"] = m["bytes"]
    out["exists"] = True
    out["skeleton"] = m["skeleton"]
    out["aabox"] = m.get("aabox")
    out["sphere"] = m.get("sphere")
    out["model_color"] = m.get("model_color")
    out["animation_list"] = [
        OrderedDict(name=a, found=(["rs/" + a] if
                                   os.path.isfile(os.path.join(rs_root, a.replace("/", os.sep)))
                                   else []))
        for a in m["animation_list"]]
    out["meshes"] = [
        OrderedDict(name=n, mesh=r["mesh"], material=r["material"], texture=r["texture"])
        for n in m["mesh_list"]
        for r in [idx.resolve_mesh(n)]]
    return out


def resolve_item_meshes(rs_root, idx, items):
    """Mesh dari `_item.ini`: `field_meshN = staticmodel/*.txt` ATAU nama telanjang."""
    out = OrderedDict()
    for sec, it in (items or {}).items():
        m = it.get("meshes") or {}
        rows = []
        for fam in ("field_mesh", "equip_mesh", "body_mesh", "hand_mesh"):
            for v in (m.get(fam) or []):
                if not v:
                    continue
                if str(v).lower().endswith(".txt"):
                    p = _model_cfg_path(rs_root, v)
                    names = read_model_cfg(p)["mesh_list"] if p else []
                    for nm in names:
                        r = idx.resolve_mesh(nm)
                        rows.append(OrderedDict(family=fam, source=v, mesh_name=nm,
                                                mesh=r["mesh"], material=r["material"],
                                                texture=r["texture"]))
                else:
                    r = idx.resolve_mesh(v)
                    rows.append(OrderedDict(family=fam, source=v, mesh_name=v,
                                            mesh=r["mesh"], material=r["material"],
                                            texture=r["texture"]))
        out[sec] = rows
    return out


def load_mercenary_index(rs_root):
    """Daftar mercenary yang BENAR-BENAR ada, sesuai urutan rujukan sp2_skill.ini."""
    idx = OrderedDict()
    for name, key in (("sp2_skill.ini", "skill_group"),
                      ("sp2_attack_attribute.ini", "group")):
        p = os.path.join(rs_root, "config", name)
        if not os.path.isfile(p):
            continue
        f = IniFile(p)
        sec = "common_info" if "common_info" in f.sections else (f.order[0] if f.order else None)
        if sec is None:
            continue
        d = f.sections[sec]
        cnt = d.get("skill_group_cnt") or d.get("group_cnt")
        refs = suffixed(d, key)
        idx[name] = {"section": sec, "cnt": cnt, "refs": refs, "meta": f.meta()}
    return idx


# ------------------------------------------------------------------ views


def build_attributes(rs_root, mid):
    """[attributeID] -> view per-hit. ID = kunci join dari `_skill.ini`."""
    p = os.path.join(rs_root, "config", "mercenary", mid, "%s_attack.ini" % mid)
    if not os.path.isfile(p):
        return None, []
    f = IniFile(p)
    attrs = OrderedDict()
    unref = []
    for sec in f.order:
        if not sec.startswith("attribute"):
            continue
        sid = sec[len("attribute"):]
        if not sid.isdigit():
            unref.append(sec)
            continue
        d = f.sections[sec]
        attrs[sid] = OrderedDict(
            id=int(sid),
            slot=f.banner.get(sec),
            identity=pick(d, "type", "element_type"),
            damage=pick(d, "damage_rate", "collision_delay", "char_piercing",
                        "bound_blow_damage_rate", "disable_hit_count"),
            force=pick(d, "push_power", "push_power_linear", "blow_power",
                       "air_push_power", "air_push_power_linear", "air_blow_power",
                       "down_state_push_power_rate", "down_state_blow_power_rate",
                       "defense_push_power", "blow_target",
                       "bound_blow_force_power", "bound_blow_gravity_rate",
                       "bound_blow_jump_power",
                       "gangsi_push_power", "gangsi_blow_power",
                       "gangsi_air_push_power", "gangsi_air_blow_power",
                       "ball_push_power", "ball_blow_power",
                       "ball_air_push_power", "ball_air_blow_power"),
            range=pick(d, "move_range", "change_range1", "change_range2",
                       "change_angle_h1", "change_angle_h2", "change_angle_v1",
                       "change_angle_v2", "explosion_range", "trace_range",
                       "sensing_range", "map_collisionbox_rate"),
            timing=pick(d, "weapon_ignore_time", "explosion_wait_time", "live_time",
                        "trace_duration", "trace_speed", "trace_rotate_speed",
                        "sensing_duration", "sensing_enable_time", "move_speed"),
            guard=pick(d, "blocking_rate", "npc_blocking_rate", "FC_blocking_rate",
                       "defense_break_type", "defense_break_buff_enable",
                       "defense_break_buff", "defense_success_ani_type",
                       "wounded_defense_enable_rate", "frozen_break"),
            hit=pick(d, "attack_direction_type", "attack_method_type",
                     "enable_down_attack", "change_dir_cnt", "change_next_item_tpye",
                     "shake_camera", "team_attack_no_damage_enable"),
            target_buffs=pick(d, "target_buff_cnt", "target_buff1",
                              "target_air_buff_cnt", "target_air_buff1", "target_air_buff2",
                              "target_down_buff_cnt", "target_down_buff1",
                              "target_wound_type"),
            assets=pick(d, "explosion_effect", "extra_explosion_effect", "weapon_effect",
                        "end_explosion", "wounded_sound", "defensed_sound", "no_item_drop"),
            raw=dict(d),
            raw_notes={k: f.note(sec, k) for k in d if f.note(sec, k)},
        )
    return attrs, unref


def build_skills(rs_root, mid, attrs):
    """[skillN] -> view + combo chain ter-resolve ke [attributeID]."""
    p = os.path.join(rs_root, "config", "mercenary", mid, "%s_skill.ini" % mid)
    if not os.path.isfile(p):
        return None, []
    f = IniFile(p)
    skills = OrderedDict()
    unresolved = []
    for sec in f.order:
        if not sec.startswith("skill"):
            continue
        d = f.sections[sec]
        chain_ids = []
        n = d.get("attack_type_count")
        raw_chain = suffixed(d, "attack_type")
        if isinstance(n, int) and 0 <= n <= len(raw_chain):
            raw_chain = raw_chain[:n]
        for aid in raw_chain:
            chain_ids.append(aid)

        wounded = [d.get("attack_type%d_wounded" % (i + 1)) for i in range(len(raw_chain))]
        wounded_t = [d.get("attack_type%d_wounded_time" % (i + 1)) for i in range(len(raw_chain))]

        jump_chain = suffixed(d, "jump_attack_type")
        jn = d.get("jump_attack_type_count")
        if isinstance(jn, int) and 0 <= jn <= len(jump_chain):
            jump_chain = jump_chain[:jn]

        force_move = suffixed(d, "attack_force_move")
        force_fric = suffixed(d, "attack_force_friction")
        bullet_ang = suffixed(d, "bullet_angle")
        # `attack_type<N>_resist` = varian attribute saat menahan/menantang (OBSERVED 004 skill2)
        resist_chain = suffixed_tag(d, "attack_type", "resist")
        # varian "jump" dari force/delay
        jforce_move = suffixed(d, "jump_attack_force_move")
        jforce_fric = suffixed(d, "jump_attack_force_friction")

        sk = OrderedDict(
            section=sec,
            slot=f.banner.get(sec),
            name=d.get("name"),
            desc_name=d.get("desc_name"),
            desc=d.get("desc"),
            type=d.get("type"),
            sub_type=d.get("sub_type"),
            gauge=pick(d, "need_gauge", "skill_gauge_inc_rate"),
            motion=OrderedDict(
                ani=d.get("skill_motion"),
                time_rate=d.get("animation_time_rate"),
                end_delay=d.get("animation_end_delay"),
                end_animation=d.get("end_animation"),
                end_ani_rate=d.get("end_ani_rate"),
                loop_animation=d.get("loop_animation"),
                loop_duration=d.get("loop_duration"),
                loop_protect_duration=d.get("loop_protect_duration"),
            ),
            cancel=OrderedDict(
                pre_delay_time=d.get("pre_delay_time"),
                pre_delay_protect=d.get("pre_delay_protect"),
                pre_delay_animation=d.get("pre_delay_animation"),
                pre_delay_effect=d.get("pre_delay_effect"),
                pre_delay_all_effect=d.get("pre_delay_all_effect"),
                cancel_by_buff=d.get("skill_cancel_by_buff"),
                end_next_jump_amt=d.get("skill_end_next_jump_amt"),
                end_next_land_rate=d.get("skill_end_next_land_rate"),
                down_pre_delay_time=d.get("down_pre_delay_time"),
                down_pre_delay_animation=d.get("down_pre_delay_animation"),
            ),
            targeting=OrderedDict(
                autotarget_range=d.get("autotarget_range"),
                autotarget_min_angle=d.get("autotarget_min_angle"),
                autotarget_max_angle=d.get("autotarget_max_angle"),
                use_auto_target_value=d.get("use_auto_target_value"),
                apply_range=d.get("apply_range"),
                apply_angle=d.get("apply_angle"),
                apply_up_height=d.get("apply_up_height"),
                apply_under_height=d.get("apply_under_height"),
                range_duration=d.get("range_duration"),
                target_collision_type=d.get("target_collision_type"),
                target_wound_type=d.get("target_wound_type"),
            ),
            force=OrderedDict(
                cnt=d.get("attack_force_cnt"),
                move=force_move,
                friction=force_fric,
                init_jump_power=d.get("init_jump_power"),
                init_move_speed_jump_skill=d.get("init_move_speed_jump_skill"),
                gravity_jump_rate=d.get("skill_gravity_jump_rate"),
            ),
            jump=OrderedDict(
                enabled=d.get("enable_jumping_skill"),
                max_height=d.get("enable_jumping_skill_max_height"),
                dir_rot=d.get("enable_dir_rot_jump_skill"),
                ani=d.get("jump_skill_motion"),
                time_rate=d.get("jump_animation_time_rate"),
                end_delay=d.get("jump_animation_end_delay"),
                pre_delay_time=d.get("jump_pre_delay_time"),
                chain=jump_chain,
                force_cnt=d.get("jump_attack_force_cnt"),
                force_move=jforce_move,
                force_friction=jforce_fric,
            ),
            down=OrderedDict(
                enabled=d.get("enable_down_skill"),
                dir_rot=d.get("enable_dir_rot_down_skill"),
                no_change_fall_state=d.get("no_change_fall_state"),
            ),
            speed=OrderedDict(
                min_speed=d.get("min_speed"),
                max_speed=d.get("max_speed"),
                use_speed_random=d.get("use_speed_random"),
            ),
            bullets=OrderedDict(
                max_cnt=d.get("max_bullet_cnt"),
                angles=bullet_ang,
            ),
            circle=OrderedDict(
                magic_range=d.get("magic_circle_range"),
                magic_view=d.get("magic_circle_view"),
                magic_speed=d.get("magic_circle_move_speed"),
                magic_offset=d.get("magic_circle_offset"),
                ready_circle=d.get("ready_circle"),
                blud_guid=d.get("blud_guid_circle"),
                red_guid=d.get("red_guid_circle"),
            ),
            buffs=OrderedDict(
                owner_cnt=d.get("owner_buff_cnt"),
                owner=[d.get("owner_buff%d" % i) for i in (1, 2)],
                enemy_cnt=d.get("enemy_buff_cnt"),
                enemy=[d.get("enemy_buff1")],
                team_cnt=d.get("team_buff_cnt"),
                team=[d.get("team_buff1")],
                camera_buff=d.get("camera_buff"),
            ),
            flags=pick(d, "disable_zero_hp", "disable_boss", "disable_king",
                       "enable_attacker", "apply_posiotion_offset"),
            ui=OrderedDict(
                icon=d.get("icon"),
                emoticon=d.get("skill_emoticon"),
                camera_event=d.get("camera_event"),
                screen_blind=pick(d, "screen_blind_up_time", "screen_blind_center_time",
                                  "screen_blind_down_time"),
            ),
            # --- resolve combo chain ke angka ---
            combo_chain=chain_ids,
            combo_resist=resist_chain,
            combo_wounded=[w for w in wounded if w is not None],
            combo_wounded_time=[w for w in wounded_t if w is not None],
            hits=[],
        )
        # lapisan ground-truth: section mentah utuh, supaya tidak ada key yang hilang
        # dari view terkurasi (mis. `max_flame_cnt`, `flame_angle1..6` khusus 004).
        sk["raw"] = dict(d)
        sk["raw_notes"] = {k: f.note(sec, k) for k in d if f.note(sec, k)}

        for i, aid in enumerate(chain_ids):
            a = attrs.get(str(aid)) if attrs else None
            if a is None:
                unresolved.append((sec, i + 1, aid))
                sk["hits"].append(OrderedDict(hit=i + 1, attribute_id=aid, missing=True))
                continue
            sk["hits"].append(OrderedDict(
                hit=i + 1,
                attribute_id=aid,
                slot=a.get("slot"),
                identity=a.get("identity"),
                damage=a.get("damage"),
                force=a.get("force"),
                range=a.get("range"),
                timing=a.get("timing"),
                guard=a.get("guard"),
                hit_flags=a.get("hit"),
                assets=a.get("assets"),
                wounded_variant=sk["combo_wounded"][i] if i < len(sk["combo_wounded"]) else None,
                wounded_time=sk["combo_wounded_time"][i] if i < len(sk["combo_wounded_time"]) else None,
            ))

        skills[sec] = sk
    return skills, unresolved


def build_buffs(rs_root, mid):
    p = os.path.join(rs_root, "config", "mercenary", mid, "%s_buff.ini" % mid)
    if not os.path.isfile(p):
        return None
    f = IniFile(p)
    buffs = OrderedDict()
    for sec in f.order:
        if not sec.lower().startswith("buff"):
            continue
        d = f.sections[sec]
        buffs[sec] = OrderedDict(
            slot=f.banner.get(sec),
            name=d.get("name"),
            identity=pick(d, "type", "good_bad_type", "operation_type", "target_self"),
            duration=pick(d, "duration", "duration_npc", "duration_boss_npc"),
            damage=pick(d, "damage_rate", "enable_damage", "wound_enhance"),
            force=pick(d, "push_rate", "blow_rate", "air_push_rate", "air_blow_rate",
                       "reflect_rate", "reflect_min_power", "reflect_max_power",
                       "reflect_side"),
            move=pick(d, "speed_add_value", "speed_dash_rate", "float_friction_amt",
                      "float_gravity_amt", "float_jump_power", "float_off_height",
                      "float_blow_rate", "extra_height"),
            hp_gauge=pick(d, "get_hp", "get_gauge", "lose_hp"),
            anim=pick(d, "stun_animation", "stun_catch_animation", "float_animation",
                      "float_catch_animation", "warp_animation", "warp_catch_animation"),
            calls=pick(d, "call_attribute_cnt", "call_attribute1_index",
                       "call_attribute1_time", "call_exist_attacker"),
            killing=[d.get("killing_buff%d" % i) for i in range(1, 9)],
            suicide_exc=[d.get("suicide_exception_buff%d" % i) for i in range(1, 17)],
            immune=[d.get("immune_buff")],
            misc=pick(d, "cancel_type", "change_dummy_state", "check_drop_zone",
                      "enable_warp_position_cnt", "enable_warp_position_range",
                      "warp_position_type", "killing_exception_cnt",
                      "suicide_exception_cnt", "immune_cnt"),
            raw=dict(d),
        )
    return buffs


def build_items(rs_root, mid):
    p = os.path.join(rs_root, "config", "mercenary", mid, "%s_item.ini" % mid)
    if not os.path.isfile(p):
        return None
    f = IniFile(p)
    items = OrderedDict()
    for sec in f.order:
        if not sec.lower().startswith("item"):
            continue
        d = f.sections[sec]
        items[sec] = OrderedDict(
            slot=f.banner.get(sec),
            name=d.get("name"),
            item_type=d.get("item_type"),
            sub_type=d.get("sub_type"),
            armor_class=d.get("armor_class"),
            speed_class=d.get("speed_class"),
            meshes=OrderedDict(
                field_mesh=[d.get("field_mesh%d" % i) for i in range(4)],
                equip_mesh=[d.get("equip_mesh%d" % i) for i in range(4)],
                body_mesh=[d.get("body_mesh%d" % i) for i in range(4)],
                hand_mesh=[d.get("hand_mesh%d" % i) for i in range(4)],
            ),
            collision=OrderedDict(
                collision_mesh=d.get("collision_mesh"),
                collision_mesh_scale=d.get("collision_mesh_scale"),
            ),
            camera=OrderedDict(
                item_cam=pick(d, "item_cam_height", "item_cam_distance", "item_cam_fov",
                              "item_cam_zoom_time"),
                run_cam=pick(d, "run_cam_height", "run_cam_distance", "run_cam_fov"),
            ),
            raw=dict(d),
        )
    return items


def build_growth(rs_root, mid):
    p = os.path.join(rs_root, "config", "mercenary", mid, "%s_growth.ini" % mid)
    if not os.path.isfile(p):
        return None
    f = IniFile(p)
    out = []
    for sec in f.order:
        if not sec.lower().startswith("growth_info"):
            continue
        d = f.sections[sec]
        out.append(OrderedDict(
            section=sec,
            slot=f.banner.get(sec),
            growth_info_num=d.get("growth_info_num"),
            type=d.get("type"),
            name=d.get("name"),
            max_value=pick(d, "max_value_section1", "max_value_section2", "max_value_section3"),
            gap=pick(d, "max_value_section1_gap", "max_value_section2_gap"),
            note=f.note(sec, "name") or f.note(sec, "type"),
        ))
    return out


# ------------------------------------------------------------------ assets


ASSET_EXT = (".ani", ".skl", ".msh", ".cms", ".txt", ".wav", ".ogg", ".dds",
             ".fx", ".fxo", ".lua", ".xml", ".tga", ".png")


def _basename_index(root, cache):
    """{nama file -> [relpath...]}. Dibangun sekali per root (48k/37k file), bukan per referensi."""
    if root in cache:
        return cache[root]
    idx = {}
    for dirpath, _dn, fn in os.walk(root):
        for name in fn:
            idx.setdefault(name.lower(), []).append(
                os.path.relpath(os.path.join(dirpath, name), root).replace("\\", "/"))
    cache[root] = idx
    return idx


def collect_assets(rec, rs_root, map_root, cache=None):
    """Kumpulkan semua referensi aset dari seluruh view, lalu cek ada-tidaknya di disk."""
    if cache is None:
        cache = {}
    refs = OrderedDict((e, set()) for e in ASSET_EXT)

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            s = o.strip()
            low = s.lower()
            for e in ASSET_EXT:
                if low.endswith(e) and (" " not in s) and ("\t" not in s):
                    refs[e].add(s)
                    break

    walk(rec)

    idx_rs = _basename_index(rs_root, cache)
    idx_map = _basename_index(map_root, cache)

    resolved = OrderedDict()
    for e, names in refs.items():
        rows = []
        for n in sorted(names):
            base = n.replace("\\", "/")
            hits = []
            if os.path.isfile(os.path.join(rs_root, base)):
                hits.append("rs/%s" % base)
            if os.path.isfile(os.path.join(map_root, base)):
                hits.append("map/%s" % base)
            if not hits:
                # referensikan tanpa folder (mis. 'knight_sword', 'human_body')
                bn = os.path.basename(base).lower()
                for tag, idx in (("rs", idx_rs), ("map", idx_map)):
                    if bn in idx:
                        for rel in idx[bn][:3]:
                            hits.append("%s/%s" % (tag, rel))
            rows.append(OrderedDict(name=n, found=hits))
        resolved[e] = rows

    return OrderedDict((e, sorted(v)) for e, v in refs.items() if v), resolved


# ------------------------------------------------------------------ lua


_RE_LUA_FUNC = re.compile(r"^\s*function\s+([A-Za-z_][\w.]*(?::[\w.]+)?)\s*\(", re.M)
_RE_LUA_DATA = re.compile(r"self\.data\.([A-Za-z_]\w*)")
_RE_LUA_TOP = re.compile(r"^([A-Za-z_]\w*)\s*=\s*(.+?)\s*$", re.M)


def lua_index(rs_root):
    d = os.path.join(rs_root, "scripts")
    out = OrderedDict()
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".lua"):
            continue
        p = os.path.join(d, fn)
        t = read_text(p)
        txt = t["text"]
        funcs = _RE_LUA_FUNC.findall(txt)
        datarefs = sorted(set(_RE_LUA_DATA.findall(txt)))
        top = OrderedDict()
        for m in _RE_LUA_TOP.finditer(txt):
            top.setdefault(m.group(1), m.group(2)[:80])
        out[fn] = OrderedDict(
            path=p, bytes=t["bytes"], codec=t["codec"],
            n_replacement=t["n_replacement"],
            functions=funcs,
            consumes_self_data=datarefs,
            top_level_assignments=top,
        )
    return out


# ------------------------------------------------------------------ output


CSV_COLS = [
    "merc", "skill_sec", "slot_label", "skill_name", "desc_name", "skill_type",
    "sub_type", "hit", "attr_id", "hit_slot",
    "damage_rate", "collision_delay", "char_piercing",
    "push_power", "blow_power", "air_push_power", "air_blow_power",
    "down_push_rate", "down_blow_rate", "defense_push_power",
    "blocking_rate", "npc_blocking_rate", "fc_blocking_rate",
    "shake_camera", "weapon_ignore_time", "explosion_range", "move_range",
    "trace_range", "sensing_range",
    "element_type", "attack_direction_type", "attack_method_type", "blow_target",
    "explosion_effect", "wounded_sound", "defensed_sound",
    "motion_ani", "pre_delay_ms", "gauge_need", "gauge_inc", "cancel_by_buff",
    "animation_end_delay", "animation_time_rate", "autotarget_range",
    "force_move", "force_friction",
]


def csv_row(mid, sk, h):
    def g(sec, key):
        v = (sk.get(sec) or {}).get(key)
        return "" if v is None else v

    a_force = h.get("force") or {}
    a_range = h.get("range") or {}
    a_time = h.get("timing") or {}
    a_guard = h.get("guard") or {}
    a_dmg = h.get("damage") or {}
    a_hit = h.get("hit_flags") or {}
    a_ast = h.get("assets") or {}
    mot = sk.get("motion") or {}
    can = sk.get("cancel") or {}
    gau = sk.get("gauge") or {}
    tgt = sk.get("targeting") or {}
    frc = sk.get("force") or {}

    def fmt(v):
        if isinstance(v, list):
            return "|".join(str(x) for x in v)
        return "" if v is None else v

    return [
        mid, sk.get("section"), sk.get("slot"), sk.get("name"), sk.get("desc_name"),
        sk.get("type"), sk.get("sub_type"),
        h.get("hit"), h.get("attribute_id"), h.get("slot"),
        a_dmg.get("damage_rate"), a_dmg.get("collision_delay"), a_dmg.get("char_piercing"),
        a_force.get("push_power"), a_force.get("blow_power"),
        a_force.get("air_push_power"), a_force.get("air_blow_power"),
        a_force.get("down_state_push_power_rate"), a_force.get("down_state_blow_power_rate"),
        a_force.get("defense_push_power"),
        a_guard.get("blocking_rate"), a_guard.get("npc_blocking_rate"),
        a_guard.get("FC_blocking_rate"),
        a_hit.get("shake_camera"), a_time.get("weapon_ignore_time"),
        a_range.get("explosion_range"), a_range.get("move_range"),
        a_range.get("trace_range"), a_range.get("sensing_range"),
        (h.get("identity") or {}).get("element_type"),
        a_hit.get("attack_direction_type"), a_hit.get("attack_method_type"),
        a_force.get("blow_target"),
        a_ast.get("explosion_effect"), a_ast.get("wounded_sound"), a_ast.get("defensed_sound"),
        fmt(mot.get("ani")), can.get("pre_delay_time"), gau.get("need_gauge"),
        gau.get("skill_gauge_inc_rate"), can.get("cancel_by_buff"),
        mot.get("end_delay"), mot.get("time_rate"), tgt.get("autotarget_range"),
        fmt(frc.get("move")), fmt(frc.get("friction")),
    ]


def write_csv(path, all_rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(CSV_COLS)
        for r in all_rows:
            w.writerow(r)


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if c is None else str(c).replace("|", "/") for c in r) + " |")
    return out


def write_markdown(path, payload):
    L = []
    L.append("# Ringkasan Angka Combat — LostSaga Rebirth (Fase 1)\n")
    L.append("Skema `%s`. Sumber: `extracted/rs/config/` + `scripts/*.lua`.\n" % SCHEMA)
    g = payload.get("global") or {}
    if g.get("combo"):
        L.append("## Combo global (`sp2_char.ini [combo]`)\n")
        L += md_table(list(g["combo"].keys()), [list(g["combo"].values())])
        L.append("")
    if g.get("auto_target"):
        L.append("## Auto-target global (`[auto_target]`)\n")
        L += md_table(list(g["auto_target"].keys()), [list(g["auto_target"].values())])
        L.append("")

    ch = (g.get("characters") or {})
    if ch:
        L.append("## Rantai model karakter (`[characterN] -> model_file -> #MODEL_CFG`)\n")
        L.append("Config mercenary **tidak pernah** menyebut `.skl`/`.msh` langsung — "
                 "jalur satu-satunya lewat `model_file` di `sp2_char.ini`.\n")
        rows = []
        for k, v in ch.items():
            m = v.get("model") or {}
            rows.append([k, v.get("name"), v.get("model_file"),
                         ";".join(m.get("skeleton") or []),
                         len(m.get("animation_list") or []),
                         ";".join(x["name"] for x in (m.get("meshes") or [])),
                         (m.get("aabox") or {}).get("min"),
                         (m.get("aabox") or {}).get("max")])
        L += md_table(["sec", "name", "model_file", "skeleton .skl", "n .ani",
                       "mesh_list (.msh)", "AABOX min", "AABOX max"], rows)
        L.append("")

    for mid, rec in payload["mercenaries"].items():
        L.append("## Mercenary `%s`%s\n" % (
            mid, " — **%s**" % rec.get("display_name") if rec.get("display_name") else ""))
        src = rec.get("sources") or {}
        if src:
            L.append("*Sumber:* " + ", ".join(
                "`%s` (%s, %d section)" % (os.path.basename(v["path"]), v["codec"], v["n_sections"])
                for v in src.values() if isinstance(v, dict) and "path" in v))
            L.append("")

        sk = rec.get("skills") or {}
        if sk:
            L.append("### Skill\n")
            rows = []
            for sec, s in sk.items():
                rows.append([sec, s.get("slot"), s.get("name"), s.get("desc_name"),
                             s.get("type"), s.get("sub_type"),
                             (s.get("gauge") or {}).get("need_gauge"),
                             (s.get("motion") or {}).get("ani"),
                             (s.get("cancel") or {}).get("pre_delay_time"),
                             " -> ".join(str(x) for x in (s.get("combo_chain") or []))])
            L += md_table(["sec", "slot", "name", "desc", "ty", "sub",
                           "gauge", "motion .ani", "preDelay", "combo -> attributeID"], rows)
            L.append("")

            hits = []
            for sec, s in sk.items():
                for h in (s.get("hits") or []):
                    f = h.get("force") or {}
                    d = h.get("damage") or {}
                    gu = h.get("guard") or {}
                    hits.append([sec, h.get("hit"), h.get("attribute_id"), h.get("slot"),
                                 d.get("damage_rate"), f.get("push_power"), f.get("blow_power"),
                                 f.get("air_push_power"), f.get("air_blow_power"),
                                 gu.get("blocking_rate"), gu.get("FC_blocking_rate"),
                                 (h.get("timing") or {}).get("weapon_ignore_time"),
                                 (h.get("assets") or {}).get("explosion_effect")])
            if hits:
                L.append("### Per-hit (combo chain ter-resolve)\n")
                L += md_table(["skill", "hit", "attrID", "slot", "dmg_rate", "push",
                               "blow", "airPush", "airBlow", "blockRate", "FC_block",
                               "wpnIgnore", "explosion .txt"], hits)
                L.append("")

        buf = rec.get("buffs") or {}
        if buf:
            L.append("### Buff\n")
            rows = []
            for sec, b in buf.items():
                rows.append([sec, b.get("name"), b.get("identity", {}).get("type"),
                             (b.get("duration") or {}).get("duration"),
                             (b.get("damage") or {}).get("damage_rate"),
                             (b.get("force") or {}).get("push_rate"),
                             (b.get("hp_gauge") or {}).get("get_hp")])
            L += md_table(["sec", "name", "type", "duration", "dmg_rate",
                           "push_rate", "get_hp"], rows)
            L.append("")

        it = rec.get("items") or {}
        if it:
            L.append("### Item / mesh & collision\n")
            rows = []
            for sec, i in it.items():
                m = i.get("meshes") or {}
                c = i.get("collision") or {}
                rows.append([sec, i.get("name"), i.get("item_type"), i.get("sub_type"),
                             ";".join(x for x in (m.get("equip_mesh") or []) if x),
                             ";".join(x for x in (m.get("body_mesh") or []) if x),
                             c.get("collision_mesh"), c.get("collision_mesh_scale")])
            L += md_table(["sec", "name", "item_type", "sub_type", "equip_mesh",
                           "body_mesh", "collision .cms", "cms_scale"], rows)
            L.append("")

        imm = rec.get("item_meshes") or {}
        if imm:
            L.append("### Mesh item ter-resolve (`.msh` + material `.txt` + tekstur `.dds`)\n")
            rows2 = []
            for sec, rr in imm.items():
                for r in rr:
                    rows2.append([sec, r["family"], r["mesh_name"],
                                  ";".join(r["mesh"]), ";".join(r["material"]),
                                  ";".join(r["texture"])])
            L += md_table(["sec", "family", "mesh", "→ .msh", "→ material .txt",
                           "→ tekstur .dds"], rows2)
            L.append("")

        gr = rec.get("growth") or []
        if gr:
            L.append("### Growth\n")
            rows = [[x.get("section"), x.get("slot"), x.get("growth_info_num"),
                     x.get("type"), x.get("name"),
                     ";".join(str(v) for v in (x.get("max_value") or {}).values())]
                    for x in gr]
            L += md_table(["sec", "slot", "num", "type", "name", "max_value 1/2/3"], rows)
            L.append("")

        ast = rec.get("assets_resolved") or {}
        if ast:
            L.append("### Aset yang direferensikan (terverifikasi di disk)\n")
            for e, rows in ast.items():
                n_found = sum(1 for r in rows if r["found"])
                L.append("- **%s**: %d unik, %d teresolve. Contoh: %s" % (
                    e, len(rows), n_found,
                    ", ".join("`%s`" % r["name"] for r in rows[:6])))
            L.append("")

    L.append("## Script Lua (`scripts/*.lua`)\n")
    for fn, v in (payload.get("lua") or {}).items():
        L.append("- **%s** (%d B): %d fungsi — %s" % (fn, v["bytes"], len(v["functions"]),
                                                      ", ".join("`%s`" % f for f in v["functions"][:10])))
        if v["consumes_self_data"]:
            L.append("  - membaca `self.data.*`: " + ", ".join("`%s`" % x for x in v["consumes_self_data"][:14]))
    L.append("")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))


# ------------------------------------------------------------------ driver


def merc_display_name(rs_root, mid):
    for cand in ("%s_attack.ini", "%s_skill.ini", "%s_growth.ini"):
        p = os.path.join(rs_root, "config", "mercenary", mid, cand % mid)
        if os.path.isfile(p):
            f = IniFile(p)
            for sec, banner in f.banner.items():
                for part in banner.split(";"):
                    part = part.strip()
                    if part and not part.isascii():
                        continue
                    m = re.match(r"^\d+\.\s*(.+?)\.?$", part)
                    if m:
                        return m.group(1)
                    if part and re.match(r"^[A-Za-z0-9 _'\-]+$", part) and len(part) > 3:
                        return part
    return None


def process_merc(rs_root, map_root, mid, cache=None, idx=None):
    rec = OrderedDict()
    rec["mercenary"] = mid
    rec["display_name"] = merc_display_name(rs_root, mid)

    sources = OrderedDict()
    attrs, unref = build_attributes(rs_root, mid)
    skills, unresolved = build_skills(rs_root, mid, attrs or {})
    buffs = build_buffs(rs_root, mid)
    items = build_items(rs_root, mid)
    growth = build_growth(rs_root, mid)

    for tag, path in (("attack", os.path.join(rs_root, "config", "mercenary", mid, "%s_attack.ini" % mid)),
                      ("skill", os.path.join(rs_root, "config", "mercenary", mid, "%s_skill.ini" % mid)),
                      ("buff", os.path.join(rs_root, "config", "mercenary", mid, "%s_buff.ini" % mid)),
                      ("item", os.path.join(rs_root, "config", "mercenary", mid, "%s_item.ini" % mid)),
                      ("growth", os.path.join(rs_root, "config", "mercenary", mid, "%s_growth.ini" % mid))):
        if os.path.isfile(path):
            sources[tag] = IniFile(path).meta()

    rec["sources"] = sources
    rec["attribute_count"] = len(attrs or {})
    rec["unreferenced_attribute_sections"] = unref
    rec["unresolved_combo_refs"] = [list(x) for x in unresolved]
    rec["attributes"] = attrs
    rec["skills"] = skills
    rec["buffs"] = buffs
    rec["items"] = items
    rec["growth"] = growth
    rec["item_meshes"] = resolve_item_meshes(rs_root, idx, items) if idx else None

    refs, resolved = collect_assets(rec, rs_root, map_root, cache)
    rec["assets_refs"] = refs
    rec["assets_resolved"] = resolved
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fase 1: ekstrak angka combat LostSaga dari .ini/.lua")
    ap.add_argument("--rs-root", default=DEF_RS)
    ap.add_argument("--map-root", default=DEF_MAP)
    ap.add_argument("--out", default=DEF_OUT)
    ap.add_argument("--merc", nargs="+", default=DEF_MERC, metavar="ID",
                    help="id mercenary (mis. 001 002 003)")
    ap.add_argument("--by-ref", action="store_true",
                    help="pakai urutan mercenary dari sp2_skill.ini (abaikan --merc)")
    ap.add_argument("--limit", type=int, default=0, help="batas jumlah mercenary (0 = semua)")
    ap.add_argument("--all", action="store_true", help="semua mercenary yang ada")
    ap.add_argument("--no-global", action="store_true")
    ap.add_argument("--no-model", action="store_true",
                    help="lewati rantai #MODEL_CFG (character model_file + item mesh)")
    ap.add_argument("--no-lua", action="store_true")
    ap.add_argument("--no-csv", action="store_true")
    ap.add_argument("--no-md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    rs_root = os.path.abspath(a.rs_root)
    map_root = os.path.abspath(a.map_root)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)

    idx = load_mercenary_index(rs_root)
    all_refs = []
    for name, v in idx.items():
        for r in v["refs"]:
            all_refs.append(str(r).strip())
    # ambil id dari 'mercenary/NNN/NNN_skill.ini'
    seen = OrderedDict()
    for r in all_refs:
        m = re.search(r"mercenary/(\d+)/", r)
        if m:
            seen.setdefault(m.group(1), r)
    available = list(seen.keys())

    if a.all or a.by_ref:
        mercs = available
    else:
        mercs = list(a.merc)
    if a.limit > 0:
        mercs = mercs[:a.limit]

    if not a.quiet:
        print("[ref]  mercenary tersedia di sp2_skill.ini/sp2_attack_attribute.ini: %d" % len(available))
        print("[ref]  diproses: %s" % ", ".join(mercs))

    payload = OrderedDict()
    payload["schema"] = SCHEMA
    payload["roots"] = {"rs": rs_root, "map": map_root}
    payload["mercenary_index"] = {k: {"cnt": v["cnt"], "n_refs": len(v["refs"]),
                                      "section": v["section"]} for k, v in idx.items()}
    payload["mercenary_available"] = available

    midex = None
    if not a.no_model:
        if not a.quiet:
            print("[mdl]  index nama-file rs+map ...")
        midex = ModelIndex(rs_root, map_root)

    if not a.no_global:
        payload["global"] = load_global(rs_root, idx=midex)
    if not a.no_lua:
        payload["lua"] = lua_index(rs_root)

    rows = []
    payload["mercenaries"] = OrderedDict()
    asset_cache = {}
    for mid in mercs:
        rec = process_merc(rs_root, map_root, mid, asset_cache, midex)
        payload["mercenaries"][mid] = rec
        for sk in (rec.get("skills") or {}).values():
            for h in (sk.get("hits") or []):
                rows.append(csv_row(mid, sk, h))
        if not a.quiet:
            n_sk = len(rec.get("skills") or {})
            n_at = rec.get("attribute_count") or 0
            n_hit = sum(len(s.get("hits") or []) for s in (rec.get("skills") or {}).values())
            n_unres = len(rec.get("unresolved_combo_refs") or [])
            print("  [%s] skills=%d attributes=%d resolved_hits=%d unresolved=%d name=%r"
                  % (mid, n_sk, n_at, n_hit, n_unres, rec.get("display_name")))

    # tulis
    for mid, rec in payload["mercenaries"].items():
        p = os.path.join(out, "mercenary_%s.json" % mid)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, indent=1, ensure_ascii=False, sort_keys=False)
    gp = os.path.join(out, "global_combat.json")
    with open(gp, "w", encoding="utf-8") as fh:
        json.dump({"schema": SCHEMA, "global": payload.get("global"),
                   "lua": payload.get("lua")}, fh, indent=1, ensure_ascii=False)
    if not a.no_csv:
        write_csv(os.path.join(out, "combat_numbers.csv"), rows)
    if not a.no_md:
        write_markdown(os.path.join(out, "combat_summary.md"), payload)
    with open(os.path.join(out, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(OrderedDict(
            schema=SCHEMA,
            mercenaries=list(payload["mercenaries"].keys()),
            available=len(available),
            csv_rows=len(rows),
            files=sorted(os.listdir(out)),
        ), fh, indent=1, ensure_ascii=False)

    if not a.quiet:
        print("[out]  %s" % out)
        print("[out]  %d JSON mercenary, %d baris CSV, combat_summary.md, index.json"
              % (len(payload["mercenaries"]), len(rows)))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))