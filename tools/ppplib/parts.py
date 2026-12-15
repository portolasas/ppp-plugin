"""New parts of a solution without the designer (stage 2 of VERBUNDEN, decision of the user 15.12.; proven at the tenant
in the pac test, round 2: N2 a variable, N3 a connection reference, N5 and N7 a flow with a connector action that the
designer then saved). ppp add variable|reference|flow writes them into solution/<Name>/; they reach the tenant with the
next package, connected by ppp import, offline by the user's import. The connection itself (the sign-in) stays with the
user. ppp variables prints the variables of the solution with their values from environments/<alias>.json as text,
for whoever enters them in the tenant (decision 15.12.: the values live in environments/, no CSV).

The forms follow those the tenant took in the pac test; three differ and are not observed yet [O]: a new flow comes
off (StateCode 0), a variable may lack a default, a reference arrives without a connection. Nothing is copied from a
solution, so no name, value or ID of another component comes along. ppp verify C16 checks what these commands leave."""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from . import flows
from .project import ToolError, load_config, solution_dir

BOM = b"\xef\xbb\xbf"
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,60}")
FLOW_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_\-]{0,80}")
GUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
VARIABLES = "environmentvariabledefinitions"
DEFINITION = "environmentvariabledefinition.xml"
CONNECTOR_BASE = "/providers/Microsoft.PowerApps/apis/"
TYPES = {"100000000": "Text", "100000001": "Number", "100000002": "Boolean", "100000003": "JSON",
         "100000004": "Data source", "100000005": "Secret"}
CONNECTOR_TYPES = ("OpenApiConnection", "OpenApiConnectionWebhook", "OpenApiConnectionNotification",
                   "ApiConnection", "ApiConnectionWebhook", "ApiConnectionNotification")   # the last three: older form
TEXT_TYPE = "100000000"

VARIABLE_XML = """<environmentvariabledefinition schemaname={schema}>
{default}  <displayname default={display}>
    <label description={display} languagecode="1033" />
  </displayname>
  <introducedversion>1.0.0.0</introducedversion>
  <iscustomizable>1</iscustomizable>
  <isrequired>0</isrequired>
  <secretstore>0</secretstore>
  <type>100000000</type>
</environmentvariabledefinition>"""
REFERENCE_XML = """    <connectionreference connectionreferencelogicalname={logical}>
      <connectionreferencedisplayname>{display}</connectionreferencedisplayname>
      <connectorid>{connector}</connectorid>
      <iscustomizable>1</iscustomizable>
      <promptingbehavior>0</promptingbehavior>
      <statecode>0</statecode>
      <statuscode>1</statuscode>
    </connectionreference>"""
# off (StateCode 0): switched on after the import, once its references have connections; the pac test (N5) imported
# an activated flow whose reference the settings file bound, which ppp import does not pass [O]
FLOW_XML = """<?xml version="1.0" encoding="utf-8"?>
<Workflow WorkflowId="{{{id}}}" Name={name} xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <JsonFileName>/Workflows/{file}</JsonFileName>
  <Type>1</Type>
  <Subprocess>0</Subprocess>
  <Category>5</Category>
  <Mode>0</Mode>
  <Scope>4</Scope>
  <OnDemand>0</OnDemand>
  <TriggerOnCreate>0</TriggerOnCreate>
  <TriggerOnDelete>0</TriggerOnDelete>
  <AsyncAutodelete>0</AsyncAutodelete>
  <SyncWorkflowLogOnFailure>0</SyncWorkflowLogOnFailure>
  <StateCode>0</StateCode>
  <StatusCode>1</StatusCode>
  <RunAs>1</RunAs>
  <IsTransacted>1</IsTransacted>
  <IntroducedVersion>1.0</IntroducedVersion>
  <IsCustomizable>1</IsCustomizable>
  <BusinessProcessType>0</BusinessProcessType>
  <IsCustomProcessingStepAllowedForOtherPublishers>1</IsCustomProcessingStepAllowedForOtherPublishers>
  <ModernFlowType>0</ModernFlowType>
  <PrimaryEntity>none</PrimaryEntity>
  <LocalizedNames>
    <LocalizedName languagecode="1033" description={name} />
  </LocalizedNames>
</Workflow>
"""


# ------------------------------------------------------------------ files
def _read(path: Path) -> tuple[str, bool]:
    raw = path.read_bytes()
    return raw[len(BOM):].decode("utf-8") if raw.startswith(BOM) else raw.decode("utf-8"), raw.startswith(BOM)


def _write(path: Path, text: str, bom: bool) -> None:
    path.write_bytes((BOM if bom else b"") + text.encode("utf-8"))


def _newline(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def publisher_prefix(folder: Path) -> str:
    """The customization prefix of the solution's publisher: every new schema and logical name starts with it."""
    m = re.search(r"<CustomizationPrefix>([^<]+)</CustomizationPrefix>", _read(folder / "Other" / "Solution.xml")[0])
    if not m:
        raise ToolError(f"{folder.name}/Other/Solution.xml names no CustomizationPrefix of its publisher.")
    return m.group(1).strip()


def _schema(folder: Path, name: str) -> str:
    if not NAME.fullmatch(name):
        raise ToolError(f"{name!r}: letters, digits and _ only, starting with a letter, at most 61 characters.")
    prefix = publisher_prefix(folder)       # in the publisher's spelling (review 15.12.: abc_ not ABC_)
    return name if name.startswith(prefix + "_") else f"{prefix}_{name}"


def add_root_component(folder: Path, kind: int, guid: str) -> None:
    path = folder / "Other" / "Solution.xml"
    text, bom = _read(path)
    nl, entry = _newline(text), f'<RootComponent type="{kind}" id="{{{guid}}}" behavior="0" />'
    text, n = re.subn(r"( *)<RootComponents\s*/>", lambda m: f"{m.group(1)}<RootComponents>{nl}{m.group(1)}  {entry}{nl}"
                                                               f"{m.group(1)}</RootComponents>", text, count=1)
    if not n:
        text, n = re.subn(r"( *)</RootComponents>", lambda m: f"{m.group(1)}  {entry}{nl}{m.group(1)}</RootComponents>",
                          text, count=1)
    if not n:
        raise ToolError(f"{folder.name}/Other/Solution.xml has no RootComponents.")
    _write(path, text, bom)


# ------------------------------------------------------------------ what the solution holds
def variables_of(folder: Path) -> list[dict]:
    """schema, display name, type and default of each variable in the folder."""
    out = []
    base = folder / VARIABLES
    for path in sorted(base.glob(f"*/{DEFINITION}")) if base.is_dir() else []:
        text = _read(path)[0]
        get = lambda tag: (re.search(rf"<{tag}>(.*?)</{tag}>", text, re.S) or [None, None])[1]
        display = re.search(r'<displayname default="([^"]*)"', text)
        out.append({"schema": path.parent.name, "display": display.group(1) if display else path.parent.name,
                    "type": TYPES.get(get("type") or "", get("type") or "?"), "default": get("defaultvalue")})
    return out


def references_of(text: str) -> dict[str, str]:
    """logical name -> connector ID of each connection reference in Customizations.xml."""
    return {m.group(1): (re.search(r"<connectorid>([^<]+)</connectorid>", m.group(2)) or [None, ""])[1]
            for m in re.finditer(r'<connectionreference connectionreferencelogicalname="([^"]+)"[^>]*>(.*?)</connectionreference>',
                                 text, re.S)}


def _connector(value: str) -> str:
    value = value.strip()
    return value if value.startswith("/providers/") else CONNECTOR_BASE + value


def known_connectors(root: Path) -> set[str]:
    """Connector IDs any solution of the project already uses, in a reference or a flow: the templates (the user's
    choice 15.12.: a new part only of a kind a solution of the user holds)."""
    found: set[str] = set()
    for folder in sorted((root / "solution").glob("*")) if (root / "solution").is_dir() else []:
        cust = folder / "Other" / "Customizations.xml"
        if cust.is_file():
            found |= {c.lower() for c in references_of(_read(cust)[0]).values() if c}
        for path in sorted((folder / "Workflows").glob("*.json")) if (folder / "Workflows").is_dir() else []:
            try:
                refs = flows.load(path)["properties"].get("connectionReferences") or {}
            except (ValueError, KeyError, TypeError):
                continue
            for ref in refs.values():
                api = ((ref or {}).get("api") or {}).get("name") if isinstance(ref, dict) else None
                if api:
                    found.add(_connector(api).lower())
    return found


def _parts(flow: dict) -> list[tuple[str, dict]]:
    definition = flow["properties"]["definition"]
    items = [(n, t) for n, t in (definition.get("triggers") or {}).items()]
    return items + [(n, a) for n, a, *_ in flows.walk(definition.get("actions") or {})]


def connector_operations(flow: dict) -> list[tuple[str, str, str]]:
    """(name, connector, operation) of each connector trigger and action of a flow; the older form ApiConnection has
    no operationId: its method stands for it."""
    out = []
    for name, part in _parts(flow):
        if not (isinstance(part, dict) and part.get("type") in CONNECTOR_TYPES):
            continue
        inputs = part.get("inputs") if isinstance(part.get("inputs"), dict) else {}
        host = inputs.get("host") if isinstance(inputs.get("host"), dict) else {}
        if part["type"].startswith("OpenApi"):
            # a copy may carry connectionName with a suffix (shared_x_1) where the template has apiId
            connector = str(host.get("apiId") or "").split("/")[-1] or re.sub(r"_\d+$", "", str(host.get("connectionName") or "?"))
            operation = str(host.get("operationId") or "?")
        else:
            m = re.search(r"\['([^']+)'\]", str((host.get("connection") or {}).get("name") or ""))
            connector = re.sub(r"_\d+$", "", m.group(1)) if m else "?"
            operation = f"{part['type']} {str(inputs.get('method') or '?').lower()}"
        out.append((name, connector.lower(), operation))
    return out


def child_flows(flow: dict) -> list[tuple[str, str]]:
    """(name, workflowReferenceName) of each call of a child flow."""
    return [(n, str(((p.get("inputs") or {}).get("host") or {}).get("workflowReferenceName") or "").strip("{}").lower())
            for n, p in _parts(flow) if isinstance(p, dict) and p.get("type") == "Workflow"]


# ------------------------------------------------------------------ ppp add
def add_variable(root: Path, solution: str | None, name: str, display: str, default: str | None) -> list[str]:
    folder = solution_dir(root, solution)
    schema = _schema(folder, name)
    if any(v["schema"].lower() == schema.lower() for v in variables_of(folder)):
        raise ToolError(f"{folder.name} has the variable {schema} already.")
    path = folder / VARIABLES / schema / DEFINITION
    if path.parent.exists():
        raise ToolError(f"solution/{folder.name}/{VARIABLES}/{schema}/ exists already; look at it before adding.")
    path.parent.mkdir(parents=True)
    line = f"  <defaultvalue>{escape(default)}</defaultvalue>\n" if default is not None else ""
    path.write_bytes(VARIABLE_XML.format(schema=quoteattr(schema), default=line,
                                         display=quoteattr(display or name)).encode("utf-8"))
    return [f"ADDED variable {schema} (Text) to solution/{folder.name}/: it reaches the tenant with the next package.",
            "Its value per environment goes into environments/<alias>.json › environmentVariables "
            f'{{"{schema}": "<value>"}}; ppp variables prints them for entering. No secret there.']


def add_reference(root: Path, solution: str | None, name: str, display: str, connector: str) -> list[str]:
    folder = solution_dir(root, solution)
    logical, connector_id = _schema(folder, name), _connector(connector)
    if connector_id.lower() not in known_connectors(root):
        raise ToolError(f"No reference or flow of the project uses {connector_id.split('/')[-1]}: a new reference only for "
                        "a connector a solution holds already. First a scaffold with one action of it (card or computer "
                        "use), then the export.")
    path = folder / "Other" / "Customizations.xml"
    text, bom = _read(path)
    if logical.lower() in {k.lower() for k in references_of(text)}:
        raise ToolError(f"{folder.name} has the connection reference {logical} already.")
    nl = _newline(text)
    entry = REFERENCE_XML.format(logical=quoteattr(logical), display=escape(display or name),
                                 connector=escape(connector_id)).replace("\n", nl)
    text, n = re.subn(r"  <connectionreferences\s*/>", lambda m: f"  <connectionreferences>{nl}{entry}{nl}  </connectionreferences>",
                      text, count=1)
    if not n:
        text, n = re.subn(r"  </connectionreferences>", lambda m: f"{entry}{nl}  </connectionreferences>", text, count=1)
    if not n:
        text, n = re.subn(r"  <Languages>", lambda m: f"  <connectionreferences>{nl}{entry}{nl}  </connectionreferences>{nl}  <Languages>",
                          text, count=1)
    if not n:
        raise ToolError(f"{folder.name}/Other/Customizations.xml has no place for connection references.")
    _write(path, text, bom)
    return [f"ADDED connection reference {logical} ({connector_id.split('/')[-1]}) to solution/{folder.name}/: it reaches "
            "the tenant with the next package, without a connection.",
            "A flow uses it under properties.connectionReferences as a flow of the project does, with "
            f'"connection": {{"connectionReferenceLogicalName": "{logical}"}}. After the import the user gives it a '
            "connection (Solutions › the reference), or computer use binds an existing one the user named; then the flows "
            "that use it are switched on."]


def _shell(name: str) -> dict:
    """A manual trigger and one Compose, as the test shell of the pac test (N4), without the Terminate."""
    return {"properties": {"connectionReferences": {}, "definition": {
        "$schema": "https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#",
        "contentVersion": "1.0.0.0",
        "parameters": {"$connections": {"defaultValue": {}, "type": "Object"},
                       "$authentication": {"defaultValue": {}, "type": "SecureObject"}},
        "triggers": {"manual": {"type": "Request", "kind": "Button",
                                "inputs": {"schema": {"type": "object", "properties": {}, "required": []}}}},
        "actions": {"Compose_Start": {"type": "Compose", "inputs": name, "runAfter": {}}}},
        "templateName": ""}, "schemaVersion": "1.0.0.0"}


def flow_bytes(flow: dict) -> bytes:
    """As a tenant export: two spaces, CRLF, no BOM."""
    return json.dumps(flow, indent=2, ensure_ascii=False).replace("\n", "\r\n").encode("utf-8")


def add_flow(root: Path, solution: str | None, name: str) -> list[str]:
    folder = solution_dir(root, solution)
    if not FLOW_NAME.fullmatch(name):
        raise ToolError(f"{name!r}: letters, digits, _ and - only, starting with a letter (the name is part of the file name).")
    workflows = folder / "Workflows"
    if any(re.fullmatch(re.escape(name) + "-" + GUID + r"\.json", p.name, re.I)
           for p in (workflows.glob("*.json") if workflows.is_dir() else [])):
        raise ToolError(f"{folder.name} has a flow {name} already.")
    if not re.search(r"<RootComponents\s*/>|</RootComponents>", _read(folder / "Other" / "Solution.xml")[0]):
        raise ToolError(f"{folder.name}/Other/Solution.xml has no RootComponents.")     # before anything is written
    guid = str(uuid.uuid4())
    file = f"{name}-{guid.upper()}.json"
    workflows.mkdir(exist_ok=True)
    (workflows / file).write_bytes(flow_bytes(_shell(name)))
    (workflows / (file + ".data.xml")).write_bytes(BOM + FLOW_XML.format(id=guid, name=quoteattr(name), file=file).encode("utf-8"))
    add_root_component(folder, 29, guid)
    return [f"ADDED flow {name} to solution/{folder.name}/Workflows/{file}: a manual trigger and one Compose, off.",
            "Build trigger and actions in that JSON as in step 3. A connector trigger or action only as a copy of one a flow "
            "of the project has (ppp verify C16), with its entry under connectionReferences; a variable as a parameter "
            'with "metadata": {"schemaName": "<schema>"}. It reaches the tenant with the next package, off: after the import '
            "it is switched on once its references have connections."]


# ------------------------------------------------------------------ ppp variables
def variables(root: Path, solution: str | None, environment: str) -> list[str]:
    folder = solution_dir(root, solution)
    found = variables_of(folder)
    alias = environment or load_config(root).get("environment") or ""
    path = root / "environments" / f"{alias}.json"
    values: dict = {}
    if alias and not path.is_file():
        raise ToolError(f"environments/{alias}.json is missing: write the values there first (an offline project may "
                        "hold only environmentVariables in it).")
    if alias and path.is_file():
        try:
            values = json.loads(path.read_text(encoding="utf-8-sig")).get("environmentVariables") or {}
        except (ValueError, AttributeError):
            raise ToolError(f"environments/{alias}.json is no valid JSON object; ppp check names the fault.") from None
    if not found:
        return [f"VARIABLES: {folder.name} has no environment variables."]
    where = f"environments/{alias}.json" if alias else "no environments/<alias>.json (offline: --environment <alias>)"
    out = [f"VARIABLES of {folder.name} for {alias or '?'} ({len(found)}), values from {where}:"]
    lower = {k.lower(): v for k, v in values.items()} if isinstance(values, dict) else {}
    missing = 0
    for v in found:
        label = f"{v['schema']} ({v['display']}, {v['type']})"
        value = lower.get(v["schema"].lower())
        if v["type"] == "Secret":
            out.append(f"{label}: a secret; the user sets it in the tenant")
            if value is not None:
                out.append(f"WARNING {v['schema']} is a secret, and {where} holds a value for it: remove it from the file.")
        elif value is not None and not isinstance(value, (dict, list)):
            out.append(f"{label}: {value if isinstance(value, str) else json.dumps(value)}")
        else:
            missing += 1
            out.append(f"{label}: no value" + (f" (default {v['default']})" if v["default"] else ""))
    out.append("Entered in the tenant by the user on a card or by computer use: Solutions › "
               f"{folder.name} › Environment variables › the variable › Current value (or the import dialog).")
    if missing:
        out.append(f"{missing} without a value: ask the user on a card, then write it into "
                   + (f"environments/{alias}.json › environmentVariables." if alias else
                      "environments/<alias>.json › environmentVariables, <alias> the environment the user imports into."))
    return out


# ------------------------------------------------------------------ ppp verify: C1 and C16
NEW_FILE = re.compile(rf"{VARIABLES}/[^/]+/{DEFINITION}|Workflows/[^/]+-{GUID}\.json(?:\.data\.xml)?")


def added_parts(extra: list[str]) -> list[str]:
    """The added files of the kinds ppp add writes; C1 lets them pass, C16 checks them."""
    return [f for f in extra if NEW_FILE.fullmatch(f)]


def _flow(data: bytes) -> dict | None:
    try:
        flow = json.loads(data.decode("utf-8-sig"))
        flow["properties"]["definition"]
        return flow
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return None


def _other_folders(root: Path, folder: Path) -> list[Path]:
    base = root / "solution"
    return [p for p in sorted(base.glob("*")) if p.is_dir() and p.resolve() != folder.resolve()] if base.is_dir() else []


def check(rep, root: Path, folder: Path, data: dict, base_data: dict, added: list[str], changed: list[str]) -> None:
    """C16: what ppp add leaves, and the rule of the user 15.12. that a connector trigger or action of a new or changed
    flow is a copy of one a flow of the project has (the template: the base of this solution or another solution)."""
    solution_xml = data.get("Other/Solution.xml", b"").decode("utf-8-sig", "replace")
    roots = {g.lower() for g in re.findall(rf'<RootComponent type="29" id="\{{({GUID})\}}"', solution_xml)}
    for f in added:
        if f.endswith(".data.xml") and f[:-len(".data.xml")] not in data:
            rep.error(f"C16 {f} has no flow JSON beside it")
        elif f.endswith(".data.xml"):
            if not re.search(r"<StateCode>0</StateCode>", data[f].decode("utf-8-sig", "replace")):
                rep.error(f"C16 {f.split('/')[-1]}: a new flow comes off (StateCode 0, as ppp add flow writes it); it is "
                          "switched on after the import, once its references have connections")
        elif f.endswith(".json"):
            guid = re.search(rf"-({GUID})\.json$", f).group(1).lower()
            if f + ".data.xml" not in data:
                rep.error(f"C16 {f.split('/')[-1]} has no .data.xml: the import would not know the flow (ppp add flow writes both)")
            if guid not in roots:
                rep.error(f"C16 {f.split('/')[-1]} is no RootComponent in Other/Solution.xml (type 29, ppp add flow enters it)")
        elif f.endswith(DEFINITION):
            text = data[f].decode("utf-8-sig", "replace")
            m = re.search(r'schemaname="([^"]+)"', text)
            if not m or m.group(1) != f.split("/")[1]:
                rep.error(f"C16 {f}: the schemaname differs from its folder name")
            if not re.search(rf"<type>{TEXT_TYPE}</type>", text):
                rep.error(f"C16 {f}: a new variable only of type Text (ppp add variable); another type comes from the "
                          "designer (user, 15.12.)")
    # the pools: what this solution had at the base, and what the other solutions of the project hold
    templates: set[tuple[str, str]] = set()
    for f, raw in base_data.items():
        flow = _flow(raw) if f.startswith("Workflows/") and f.endswith(".json") else None
        templates |= {(c, o) for _, c, o in connector_operations(flow)} if flow else set()
    base_refs = references_of(base_data.get("Other/Customizations.xml", b"").decode("utf-8-sig", "replace"))
    connectors = {c.split("/")[-1].lower() for c in base_refs.values() if c} | {c for c, _ in templates}
    flow_ids = {m.group(1).lower() for f in data for m in [re.search(rf"-({GUID})\.json$", f)] if m and f.startswith("Workflows/")}
    other_refs, other_vars = set(), set()
    for other in _other_folders(root, folder):
        for path in sorted((other / "Workflows").glob("*.json")) if (other / "Workflows").is_dir() else []:
            flow = _flow(path.read_bytes())
            templates |= {(c, o) for _, c, o in connector_operations(flow)} if flow else set()
            m = re.search(rf"-({GUID})\.json$", path.name)
            flow_ids |= {m.group(1).lower()} if m else set()
        cust = other / "Other" / "Customizations.xml"
        refs = references_of(_read(cust)[0]) if cust.is_file() else {}
        other_refs |= {k.lower() for k in refs}
        connectors |= {c.split("/")[-1].lower() for c in refs.values() if c}
        other_vars |= {v["schema"].lower() for v in variables_of(other)}
    connectors |= {c for c, _ in templates}
    own = references_of(data.get("Other/Customizations.xml", b"").decode("utf-8-sig", "replace"))
    own_refs = {k.lower() for k in own}
    # a new reference only for a connector the project used before (user 15.12.; also when written by hand)
    for logical, connector in own.items():
        if logical.lower() not in {k.lower() for k in base_refs} and connector.split("/")[-1].lower() not in connectors:
            rep.error(f"C16 connection reference {logical} is new and its connector {connector.split('/')[-1]} is in no "
                      "flow or reference of the project: a scaffold with one action of it first")
    own_vars = {f.split("/")[1].lower() for f in data if f.startswith(VARIABLES + "/") and f.endswith(DEFINITION)}
    checked = 0
    for f in sorted(set(changed) | set(added)):
        if not (f.startswith("Workflows/") and f.endswith(".json")):
            continue
        flow = _flow(data[f])
        if not flow:
            continue        # C2 reports it
        short, checked = f.split("/")[-1], checked + 1
        # references and variables the flow had at the base are no news: only what came is checked (review 15.12.)
        before = _flow(base_data[f]) if f in base_data else None
        had_refs = {((r or {}).get("connection") or {}).get("connectionReferenceLogicalName", "").lower()
                    for r in ((before or {}).get("properties", {}).get("connectionReferences") or {}).values() if isinstance(r, dict)}
        had_vars = {str(((p or {}).get("metadata") or {}).get("schemaName") or "").lower()
                    for p in ((before or {}).get("properties", {}).get("definition", {}).get("parameters") or {}).values()
                    if isinstance(p, dict)}
        for name, target in child_flows(flow):
            if target and target not in flow_ids:
                rep.error(f"C16 {short} :: {name} calls the flow {target}, which is in no solution of the project")
        for name, connector, operation in connector_operations(flow):
            if (connector, operation) not in templates:
                rep.error(f"C16 {short} :: {name} uses {connector} {operation}, which no flow of the project has: copy a "
                          "trigger or action the designer saved; for a new kind a scaffold with it first (card or computer use)")
        for key, ref in (flow["properties"].get("connectionReferences") or {}).items():
            logical = (((ref or {}).get("connection") or {}).get("connectionReferenceLogicalName") or "") if isinstance(ref, dict) else ""
            if not logical or logical.lower() in own_refs or logical.lower() in had_refs:
                continue
            if logical.lower() in other_refs:
                rep.warn(f"C16 {short} :: connection reference {logical} lies only in another solution of the project; the "
                         "import needs it in the environment already")
            else:
                rep.error(f"C16 {short} :: connection reference {logical} ({key}) is in no solution of the project: "
                          "ppp add reference, or the logical name of an existing one")
        for pname, param in (flow["properties"]["definition"].get("parameters") or {}).items():
            schema = ((param or {}).get("metadata") or {}).get("schemaName") if isinstance(param, dict) else None
            if not schema or schema.lower() in own_vars or schema.lower() in had_vars:
                continue
            if schema.lower() in other_vars:
                rep.warn(f"C16 {short} :: variable {schema} lies only in another solution of the project; the import needs "
                         "it in the environment already")
            else:
                rep.error(f"C16 {short} :: parameter {pname} names the variable {schema}, which no solution of the project "
                          "has: ppp add variable")
    if checked:
        rep.info(f"C16 {checked} new or changed flows checked: connector steps from the project's flows, references and "
                 "variables present")
