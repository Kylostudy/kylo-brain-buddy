"""Additive routing: new story trials never change pinned legacy validators."""
import uuid
import seven_stories as seven
import seven_caption_v2 as caption_v2
import seven_series as series
import exam_situations as exsit
import exam_situations_i18n as exi
import school_situations as school
import school_situations_v2 as school2
import school_situations_i18n as sci
import free_exam_posters as posters
import free_exam_posters_v2 as posters_v2
import free_exam_posters_v3 as posters_v3
import free_exam_posters_v4 as posters_v4
import poster_topics as poster_topics
import poster_additions as additions


def validate_recipe(raw):
    if additions.targeted(raw):
        return additions.scope_for(raw).validate(raw)
    if poster_topics.targeted(raw):
        return poster_topics.validate(raw)
    if posters_v4.targeted(raw):
        return posters_v4.validate(raw)
    if posters_v3.targeted(raw):
        return posters_v3.validate(raw)
    if posters_v2.targeted(raw):
        return posters_v2.validate(raw)
    if posters.targeted(raw):
        return posters.validate(raw)
    if sci.targeted(raw):
        return sci.validate(raw)
    if school2.targeted(raw):
        return school2.validate(raw)
    if school.targeted(raw):
        return school.validate(raw)
    if exi.targeted(raw):
        return exi.validate(raw)
    if exsit.targeted(raw):
        return exsit.validate(raw)
    if series.targeted(raw):
        return series.validate(raw)
    if caption_v2.targeted(raw):
        return caption_v2.validate(raw)
    if seven.targeted(raw):
        return seven.validate(raw)
    from exam_sim_runtime import validate_recipe as legacy
    return legacy(raw)


def _same_json_value(value, expected):
    """JSON equality where 5 and 5.0 are one number (JS senders drop .0); bools stay distinct."""
    if isinstance(expected, bool) or isinstance(value, bool):
        return type(value) is type(expected) and value == expected
    if isinstance(expected, (int, float)) and isinstance(value, (int, float)):
        return value == expected
    if isinstance(expected, dict):
        return isinstance(value, dict) and set(value) == set(expected) and all(_same_json_value(value[k], expected[k]) for k in expected)
    if isinstance(expected, list):
        return isinstance(value, list) and len(value) == len(expected) and all(_same_json_value(a, b) for a, b in zip(value, expected))
    return type(value) is type(expected) and value == expected


def canonical_poster_registration(raw):
    """Swap a numerically identical poster recipe for the exact pinned contract copy, in place."""
    if isinstance(raw, dict) and raw.get('operation') == 'register_recipe' and additions.targeted(raw.get('payload')):
        scope = additions.scope_for(raw['payload'])
        exact = scope.RECIPES.get(raw['payload'].get('recipe_id'))
        if exact is not None and _same_json_value(raw['payload'], exact):
            raw['payload'] = scope.template(exact['recipe_id'])
        return raw
    if isinstance(raw, dict) and raw.get('operation') == 'register_recipe' and isinstance(raw.get('payload'), dict) and poster_topics.targeted(raw['payload']):
        exact = poster_topics.RECIPES.get(raw['payload'].get('recipe_id'))
        if exact is not None and _same_json_value(raw['payload'], exact):
            raw['payload'] = poster_topics.template(exact['recipe_id'])
        return raw
    if isinstance(raw, dict) and raw.get('operation') == 'register_recipe' and isinstance(raw.get('payload'), dict):
        module = posters_v4 if posters_v4.targeted(raw['payload']) else posters_v3 if posters_v3.targeted(raw['payload']) else posters_v2 if posters_v2.targeted(raw['payload']) else posters
        exact = module.RECIPES.get(raw['payload'].get('recipe_id'))
        if exact is not None and _same_json_value(raw['payload'], exact):
            raw['payload'] = module.template(exact['day_index'])
    return raw


def validate_command(raw):
    from contract import keys
    canonical_poster_registration(raw)
    if additions.command_targeted(raw):
        return additions.scope_for(raw['payload']).validate_command(raw)
    if isinstance(raw, dict) and (poster_topics.targeted(raw.get("payload")) or (raw.get("operation") == "self_check" and isinstance(raw.get("payload"), dict) and raw["payload"].get("contract_id") == poster_topics.CONTRACT_ID)):
        return poster_topics.validate_command(raw)
    if isinstance(raw, dict) and (posters_v4.targeted(raw.get("payload")) or (raw.get("operation") == "self_check" and isinstance(raw.get("payload"), dict) and raw["payload"].get("contract_id") == posters_v4.CONTRACT_ID)):
        return posters_v4.validate_command(raw)
    if isinstance(raw, dict) and (posters_v3.targeted(raw.get("payload")) or (raw.get("operation") == "self_check" and isinstance(raw.get("payload"), dict) and raw["payload"].get("contract_id") == posters_v3.CONTRACT_ID)):
        return posters_v3.validate_command(raw)
    if isinstance(raw, dict) and (posters_v2.targeted(raw.get("payload")) or (raw.get("operation") == "self_check" and isinstance(raw.get("payload"), dict) and raw["payload"].get("contract_id") == posters_v2.CONTRACT_ID)):
        return posters_v2.validate_command(raw)
    if isinstance(raw, dict) and (posters.targeted(raw.get('payload')) or (raw.get('operation') == 'self_check' and isinstance(raw.get('payload'), dict) and raw['payload'].get('contract_id') == posters.CONTRACT_ID)):
        return posters.validate_command(raw)
    if isinstance(raw, dict) and (sci.targeted(raw.get('payload')) or (raw.get('operation') == 'self_check' and isinstance(raw.get('payload'), dict) and raw['payload'].get('contract_id') == sci.CONTRACT_ID)):
        return sci.validate_command(raw)
    if isinstance(raw, dict) and (exi.targeted(raw.get('payload')) or (raw.get('operation') == 'self_check' and isinstance(raw.get('payload'), dict) and raw['payload'].get('contract_id') == exi.CONTRACT_ID)):
        return exi.validate_command(raw)
    if isinstance(raw, dict) and (series.targeted(raw.get("payload")) or raw.get("operation") == "self_check"):
        return series.validate_command(raw)
    if isinstance(raw, dict) and isinstance(raw.get("payload"), dict):
        p, op = raw["payload"], raw.get("operation")
        if school2.targeted(p):
            if op == "register_recipe":
                keys(raw, {"schema_version", "delivery_id", "operation", "payload"}, {"schema_version", "delivery_id", "operation", "payload"})
                if type(raw["schema_version"]) is not int or raw["schema_version"] != 1 or str(uuid.UUID(raw["delivery_id"])) != raw["delivery_id"]:
                    raise ValueError("school_command_invalid")
                school2.validate(p)
                return raw
            if op == "start_series":
                raise ValueError("trial_only_recipe")
            if op == "trial" and p.get("recipe_id") not in {school2.recipe_id(t) for t in school2.READY}:
                raise ValueError("school_trial_invalid")
        elif school.targeted(p):
            if op == "register_recipe":
                keys(raw, {"schema_version", "delivery_id", "operation", "payload"}, {"schema_version", "delivery_id", "operation", "payload"})
                if type(raw["schema_version"]) is not int or raw["schema_version"] != 1 or str(uuid.UUID(raw["delivery_id"])) != raw["delivery_id"]:
                    raise ValueError("school_command_invalid")
                school.validate(p)
                return raw
            if op == "start_series":
                raise ValueError("trial_only_recipe")
            if op == "trial" and (p.get("version") != "v1" or p.get("recipe_id") not in {school.recipe_id(t) for t in school.TOPICS}):
                raise ValueError("school_trial_invalid")
        if exsit.targeted(p) or str(p.get("recipe_id", "")).startswith("exam-situation-"):
            if op == "register_recipe":
                keys(raw, {"schema_version", "delivery_id", "operation", "payload"}, {"schema_version", "delivery_id", "operation", "payload"})
                if type(raw["schema_version"]) is not int or raw["schema_version"] != 1 or str(uuid.UUID(raw["delivery_id"])) != raw["delivery_id"]:
                    raise ValueError("exsit_command_invalid")
                exsit.validate(p)
                return raw
            if op == "start_series":
                raise ValueError("trial_only_recipe")
            if op == "trial" and (p.get("version") != "v1" or p.get("recipe_id") not in {exsit.recipe_id(e) for e in exsit.EXAMS}):
                raise ValueError("exsit_trial_invalid")
        if op == "register_recipe" and seven.targeted(p):
            keys(raw, {"schema_version", "delivery_id", "operation", "payload"}, {"schema_version", "delivery_id", "operation", "payload"})
            if type(raw["schema_version"]) is not int or raw["schema_version"] != 1 or str(uuid.UUID(raw["delivery_id"])) != raw["delivery_id"]:
                raise ValueError("seven_command_invalid")
            validate_recipe(p)
            return raw
        if str(p.get("recipe_id", "")).startswith("seven-stories-"):
            if op == "start_series":
                raise ValueError("trial_only_recipe")
            if op == "trial" and (p.get("version") not in {"v1", "v2"} or p.get("recipe_id") not in {seven.template(s)["recipe_id"] for s in seven.STORIES}):
                raise ValueError("seven_trial_invalid")
    from exam_sim_runtime import validate_command as legacy
    return legacy(raw)