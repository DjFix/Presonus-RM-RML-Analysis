"""Lossless JSON sharing of sources/repository_sources; no admission policy.

IDs match registry source_sets: SHA256 of compact ensure_ascii JSON encoding of
list(mapping.items()). Insertion order and structured provider values are kept.
Only the two binding fields can be referenced. Existing validators retain all
path, digest, formatting, provider, original identity and readiness decisions.
"""
import hashlib
import json
import re

FIELDS = frozenset(('sources', 'repository_sources'))
TABLE = 'shared_source_maps'
REFS = 'source_map_refs'
ID = re.compile(r'[0-9a-f]{64}\Z')


def _mapping_bytes(mapping):
    if not isinstance(mapping, dict) or not all(isinstance(key, str) for key in mapping):
        raise ValueError('Source map must be a string-keyed dictionary')
    try:
        return json.dumps(list(mapping.items()), ensure_ascii=True,
                          separators=(',', ':'), allow_nan=False).encode()
    except (TypeError, ValueError) as error:
        raise ValueError('Source map values must be finite JSON data') from error


def source_map_id(mapping):
    return hashlib.sha256(_mapping_bytes(mapping)).hexdigest()


def resolve_document(document):
    """Expand compact bindings before existing consumers see rows or proofs.

    Legacy JSON is returned by identity, including legacy pending lists. Each
    referenced map is the same dict object throughout one resolved document.
    Caller hashes/fingerprints remain those of the original serialized file.
    """
    table = document.get(TABLE) if isinstance(document, dict) else None
    if table is None:
        def reject_orphan_refs(value):
            if isinstance(value, dict):
                if REFS in value or TABLE in value:
                    raise ValueError('Shared source map table missing or misplaced')
                for field, child in value.items():
                    if field not in FIELDS:
                        reject_orphan_refs(child)
            elif isinstance(value, list):
                for child in value:
                    reject_orphan_refs(child)
        reject_orphan_refs(document)
        return document
    if (not isinstance(table, dict) or set(table) != {'version', 'maps'}
            or type(table['version']) is not int or table['version'] != 1
            or not isinstance(table['maps'], dict)):
        raise ValueError('Invalid or unknown shared source map format')
    maps = table['maps']
    for identifier, mapping in maps.items():
        if not isinstance(identifier, str) or not ID.fullmatch(identifier):
            raise ValueError('Invalid source map ID')
        if source_map_id(mapping) != identifier:
            raise ValueError('Tampered shared source map')

    def expand(value, root=False):
        if isinstance(value, list):
            return [expand(child) for child in value]
        if not isinstance(value, dict):
            return value
        if TABLE in value and not root:
            raise ValueError('Nested shared source map table is not supported')
        refs = value.get(REFS, {})
        if REFS in value and (not isinstance(refs, dict) or not refs):
            raise ValueError('Source map references must be a nonempty dictionary')
        if set(refs) - FIELDS:
            raise ValueError('Unknown source map reference field')
        for field, identifier in refs.items():
            if field in value:
                raise ValueError('Conflicting inline source map and reference')
            if not isinstance(identifier, str) or not ID.fullmatch(identifier):
                raise ValueError('Invalid source map reference ID')
            if identifier not in maps:
                raise ValueError('Referenced source map is missing')
        result = {}
        for key, child in value.items():
            if key not in (TABLE, REFS):
                # Bindings are opaque JSON values. Do not reinterpret provider
                # value forms or apply stricter hash-value policy here.
                result[key] = child if key in FIELDS else expand(child)
        for field, identifier in refs.items():
            result[field] = maps[identifier]
        return result
    return expand(document, root=True)


def compact_document(document):
    """Return a new compact dict proof/fragment without mutating caller data.

    Works recursively for function rows, prior_evidence and proposed_readiness.
    Legacy pending lists stay readable; writers can wrap lists in functions.
    """
    if not isinstance(document, dict):
        raise ValueError('Compact writer requires a dictionary document')
    expanded = resolve_document(document)
    maps = {}

    def compact(value):
        if isinstance(value, list):
            return [compact(child) for child in value]
        if not isinstance(value, dict):
            return value
        result, refs = {}, {}
        for key, child in value.items():
            if key in FIELDS:
                identifier = source_map_id(child)
                if identifier in maps and _mapping_bytes(maps[identifier]) != _mapping_bytes(child):
                    raise ValueError('Conflicting shared map ID')
                maps.setdefault(identifier, child)
                refs[key] = identifier
            else:
                result[key] = compact(child)
        if refs:
            result[REFS] = refs
        return result
    result = compact(expanded)
    if maps:
        result[TABLE] = {'version': 1, 'maps': maps}
    return result
