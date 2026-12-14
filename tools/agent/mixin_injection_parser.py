"""Read Mixin method annotations from Java class files without executing code."""
from __future__ import annotations
import struct
from artifact_mixin_targets import Reader, decode_modified_utf8

MAX_ANNOTATIONS = 100_000
MAX_DEPTH = 32
INJECTION_PREFIXES = (
    "Lorg/spongepowered/asm/mixin/injection/",
    "Lcom/llamalad7/mixinextras/injector/",
)
KINDS = {"Inject", "Redirect", "ModifyArg", "ModifyArgs", "ModifyConstant",
         "ModifyVariable", "ModifyExpressionValue", "WrapOperation",
         "WrapWithCondition", "WrapMethod", "ModifyReceiver", "ModifyReturnValue"}


def injections(data):
    """Return literal injection annotations; missing defaults remain unknown."""
    r = Reader(data)
    if r.take(4) != b"\xca\xfe\xba\xbe":
        raise ValueError("invalid Java class magic")
    r.u2(); r.u2()
    count = r.u2()
    if not count:
        raise ValueError("invalid constant pool")
    cp = [None] * count
    i = 1
    while i < count:
        tag = r.u1()
        if tag == 1:
            cp[i] = ("utf8", r.take(r.u2()))
        elif tag == 3:
            cp[i] = ("int", struct.unpack(">i", r.take(4))[0])
        elif tag in (4,):
            r.take(4)
        elif tag in (5, 6):
            r.take(8); i += 1
            if i >= count: raise ValueError("invalid wide constant")
        elif tag in (7, 8, 16, 19, 20):
            r.take(2)
        elif tag in (9, 10, 11, 12, 17, 18):
            r.take(4)
        elif tag == 15:
            r.take(3)
        else:
            raise ValueError("unsupported constant pool tag")
        i += 1

    def utf(index):
        if not 0 < index < len(cp) or not cp[index] or cp[index][0] != "utf8":
            raise ValueError("invalid UTF-8 constant")
        return decode_modified_utf8(cp[index][1])

    def constant(index):
        if not 0 < index < len(cp) or not cp[index] or cp[index][0] != "int":
            return None
        return cp[index][1]

    values = 0
    def annotation(ar, depth):
        nonlocal values
        if depth > MAX_DEPTH: raise ValueError("annotation depth limit")
        desc = utf(ar.u2()); pairs = {}
        for _ in range(ar.u2()):
            key = utf(ar.u2())
            if key in pairs: raise ValueError("duplicate annotation element")
            pairs[key] = element(ar, depth + 1)
        return {"desc":desc, "values":pairs}

    def element(ar, depth):
        nonlocal values
        values += 1
        if values > MAX_ANNOTATIONS or depth > MAX_DEPTH:
            raise ValueError("annotation limit")
        kind = chr(ar.u1())
        if kind in "BCDFIJSZ":
            return {"kind":kind,"value":constant(ar.u2())}
        if kind in "sc":
            return {"kind":kind,"value":utf(ar.u2())}
        if kind == "e":
            return {"kind":kind,"type":utf(ar.u2()),"value":utf(ar.u2())}
        if kind == "@": return {"kind":kind,"value":annotation(ar, depth + 1)}
        if kind == "[":
            return {"kind":kind,"value":[element(ar,depth+1) for _ in range(ar.u2())]}
        raise ValueError("unsupported annotation element")

    def skip_members():
        for _ in range(r.u2()):
            r.take(6)
            for _ in range(r.u2()):
                r.u2(); r.take(r.u4())

    r.take(6); r.take(r.u2()*2)  # access, this, super, interfaces
    skip_members()  # fields
    result=[]
    for _ in range(r.u2()):
        r.u2(); name=utf(r.u2()); descriptor=utf(r.u2())
        for _ in range(r.u2()):
            attr=utf(r.u2()); content=r.take(r.u4())
            if attr not in ("RuntimeVisibleAnnotations", "RuntimeInvisibleAnnotations"):
                continue
            ar=Reader(content)
            for _ in range(ar.u2()):
                a=annotation(ar,0)
                desc=a["desc"]
                if not desc.startswith(INJECTION_PREFIXES) or not desc.endswith(";"):
                    continue
                kind=desc.rsplit("/",1)[-1][:-1]
                if kind not in KINDS:
                    continue
                raw=a["values"].get("method", {})
                selectors=[]
                if raw.get("kind")=="[":
                    selectors=[v["value"] for v in raw["value"]
                               if v.get("kind")=="s" and isinstance(v.get("value"),str)]
                elif raw.get("kind")=="s":
                    selectors=[raw["value"]]
                selectors=[s for s in selectors if s and "\x00" not in s]
                cancel=a["values"].get("cancellable",{})
                cancellable=(bool(cancel["value"]) if cancel.get("kind")=="Z" and
                             cancel.get("value") in (0,1) else None)
                ats=[]
                at=a["values"].get("at",{})
                nested=at.get("value",[]) if at.get("kind")=="[" else ([at] if at.get("kind")=="@" else [])
                for value in nested:
                    if value.get("kind")!="@": continue
                    entry=value["value"]
                    if entry.get("desc")!="Lorg/spongepowered/asm/mixin/injection/At;": continue
                    fields=entry["values"]
                    ats.append({k:fields[k]["value"] for k in ("value","target","ordinal","shift")
                                if k in fields and fields[k].get("kind") in ("s","I","e")})
                result.append({"handler":name,"handler_descriptor":descriptor,"kind":kind,
                               "selectors":selectors,"at":ats,"cancellable":cancellable})
            if ar.offset != len(content): raise ValueError("trailing annotation bytes")
    for _ in range(r.u2()):
        r.u2(); r.take(r.u4())
    if r.offset != len(data): raise ValueError("trailing class bytes")
    return result
