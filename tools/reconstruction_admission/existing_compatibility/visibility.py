"""Invocation-local ELF table/range cache and binding-aware archive name audit."""
from pathlib import Path
from io import BytesIO
import hashlib,subprocess,json,re
from local_symbol_evidence.adapter import EXACT, MIXER_EXACT, MIXER_GLOBAL, verify as verify_upgrade_task_locals
from elftools.elf.elffile import ELFFile

def require(v,msg):
    if not v:raise ValueError(msg)

def audit_visibility(root,lib,expected,build,digest,read,installed_prefix,receipt_bundle):
    root=Path(root).resolve();lib=Path(lib).resolve();build=Path(build).resolve();archives={};symbols={}
    for target in ('presonus_uc','presonus_cs18_components','presonus_rm_components'):
        path=build/('lib'+target+'.a');argv=['/usr/bin/nm','--defined-only',str(path)];result=subprocess.run(argv,text=True,capture_output=True,check=True);mapping={}
        for line in result.stdout.splitlines():
            parts=line.split()
            if len(parts)>=3 and len(parts[-2])==1:mapping.setdefault(parts[-1],set()).add(parts[-2])
        symbols[target]=mapping;archives[target]={'path':str(path.relative_to(root)),'sha256':digest(path),'nm_argv':argv,'nm_output':result.stdout,'nm_stderr':result.stderr}
    originals={};binary_cache=[]
    for role in ('client','server'):
        manifest=read(lib/'recovered-all'/role/'manifest.json');elfsha=manifest['sha256'];wanted={name for sha,name in expected if sha==elfsha}
        if not wanted:continue
        candidates=[]
        for field in ('source','input','elf','path','input_elf','source_elf'):
            name=manifest.get(field)
            if not isinstance(name,str):continue
            path=Path(name);path=(root/path).resolve() if not path.is_absolute() else path.resolve();require(path.is_relative_to(root),'ELF outside repository')
            if path.is_file() and digest(path)==elfsha:candidates.append(path)
        candidates=set(candidates);require(len(candidates)==1,'Original ELF cannot be located uniquely');path=candidates.pop();blob=path.read_bytes();require(hashlib.sha256(blob).hexdigest()==elfsha,'Original ELF changed during load')
        elf=ELFFile(BytesIO(blob));table=elf.get_section_by_name('.symtab');require(table is not None,'No original symbol table');byname={}
        # Parse one symbol-table iterator per original ELF; avoid repeated name index scans.
        for symbol in table.iter_symbols():
            name=symbol.name
            if name in wanted and isinstance(symbol['st_shndx'],int) and symbol['st_size']>0:byname.setdefault(name,[]).append(dict(symbol.entry))
        binary_cache.append({'role':role,'elf_sha256':elfsha,'path':str(path.relative_to(root)),'symbol_table_parses':1,'selected_names':len(wanted)})
        for name in wanted:
            found=byname.get(name,[]);require(len(found)==1,'Ambiguous/missing native symbol: '+name);s=found[0];sec=elf.get_section(s['st_shndx']);address=s['st_value'];size=s['st_size'];require(sec['sh_type']!='SHT_NOBITS' and (sec['sh_flags'] & 2) and sec['sh_addr']<=address and address+size<=sec['sh_addr']+sec['sh_size'],'Invalid native range');offset=sec['sh_offset']+address-sec['sh_addr'];body=blob[offset:offset+size];require(len(body)==size,'Short original range');binding=s['st_info']['bind'];require(binding in ('STB_LOCAL','STB_GLOBAL','STB_WEAK'),'Unsupported original binding: '+binding)
            originals[(elfsha,name)]={'role':role,'elf_sha256':elfsha,'mangled':name,'address':address,'size':size,'section':sec.name,'file_offset':offset,'bytes_sha256':hashlib.sha256(body).hexdigest(),'original_binding':binding,'execution_claimed':False}
    require(set(originals)==set(expected),'ELF cache did not cover exact reviewed identities')
    report=[];port_visibility_adaptations={}
    groups={group:set(body.split()) for group,body in re.findall(r'set\(PRESONUS_(common|cs18|rm)_SOURCES\s*\n(.*?)\n\)',(lib/'cmake/ProductionSourceGroups.cmake').read_text(),re.S)}
    require(set(groups)=={'common','cs18','rm'},'Missing real production source partitions')
    for key in expected:
        native=originals[key];role='presonus_cs18_components' if native['role']=='client' else 'presonus_rm_components';allowed={'T','W'}|({'t'} if native['original_binding']=='STB_LOCAL' else set());matches={}
        for target in ('presonus_uc',role):
            observed=symbols[target].get(key[1],set());effective_allowed=set(allowed);adaptation=None
            if native['role']=='client' and native['original_binding']=='STB_GLOBAL' and key[1] in EXACT and observed=={'t'}:
                require({(key[0],n) for n in EXACT}<=set(expected),'Finite local adaptation needs all exact3 reviewed identities')
                if target not in port_visibility_adaptations:
                    port_visibility_adaptations[target]=verify_upgrade_task_locals(root,build,Path(installed_prefix),target,EXACT,groups,None,receipt_bundle)
                    require(port_visibility_adaptations[target]['archive']['sha256']==archives[target]['sha256'],'Installed/current build archive mismatch')
                adaptation={'evidence_target':target,'scope':'Original GLOBAL to portable local t visibility adaptation for exact3 UpgradeTask destructor variants only; real owning object/unchanged actual installed role proof. No ARM ABI or native visibility equivalence claim.'}
                effective_allowed.add('t')
            if native['role']=='server' and native['original_binding']=='STB_GLOBAL' and key[1] in MIXER_GLOBAL and observed=={'t'}:
                require({(key[0],n) for n in MIXER_EXACT}<=set(expected),'Finite Mixer local adaptation requires all exact5 reviewed identities')
                route='mixer-local5:'+target
                if route not in port_visibility_adaptations:
                    port_visibility_adaptations[route]=verify_upgrade_task_locals(root,build,Path(installed_prefix),target,MIXER_EXACT,groups,None,receipt_bundle)
                    receipt=port_visibility_adaptations[route]['providers']['mixer_local5']
                    require(receipt['original_export_equivalence'] is False,'Mixer source-port route must not claim original exports')
                adaptation={'evidence_target':route,'scope':'Exact originalGLOBAL3 Mixer task destructors use explicitly reviewed portableLOCAL source visibility; originalLOCAL2 remain distinct. Actual installed UC/RM production-entry receipts required; no export/ARM ABI equivalence.'}
                effective_allowed.add('t')
            require(bool(effective_allowed&observed),'Original compiled symbol visibility missing: '+key[1]+' original='+native['original_binding']+' target='+target+' observed='+str(sorted(observed)))
            matches[target]={'observed_types':sorted(observed),'allowed_types':sorted(effective_allowed),'passing_types':sorted(effective_allowed&observed),'source_port_visibility_adaptation':adaptation}
        report.append(dict(native,archive_visibility=matches,local_text_allowed=native['original_binding']=='STB_LOCAL'))
    return archives,originals,{'passed':True,'records':report,'count':len(report),'binary_caches':binary_cache,'port_visibility_adaptations':port_visibility_adaptations,'policy':'T/W accepted for original GLOBAL/WEAK; local t additionally accepted for original STB_LOCAL; exact three original GLOBAL UpgradeTask destructors may use explicitly proved source-port local visibility with unchanged actual installed-role proof. Exact original names and each individual ELF range retained. Names/visibility are not ABI or behavior equivalence.'}
