"""Invocation-local ELF table/range cache and binding-aware archive name audit."""
from pathlib import Path
from io import BytesIO
import hashlib,subprocess
from elftools.elf.elffile import ELFFile

def require(v,msg):
    if not v:raise ValueError(msg)

def audit_visibility(root,lib,expected,build,digest,read):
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
    report=[]
    for key in expected:
        native=originals[key];role='presonus_cs18_components' if native['role']=='client' else 'presonus_rm_components';allowed={'T','W'}|({'t'} if native['original_binding']=='STB_LOCAL' else set());matches={}
        for target in ('presonus_uc',role):
            observed=symbols[target].get(key[1],set());require(bool(allowed&observed),'Original compiled symbol visibility missing: '+key[1]+' original='+native['original_binding']+' target='+target+' observed='+str(sorted(observed)));matches[target]={'observed_types':sorted(observed),'allowed_types':sorted(allowed),'passing_types':sorted(allowed&observed)}
        report.append(dict(native,archive_visibility=matches,local_text_allowed=native['original_binding']=='STB_LOCAL'))
    return archives,originals,{'passed':True,'records':report,'count':len(report),'binary_caches':binary_cache,'policy':'T/W accepted for original GLOBAL/WEAK; local t additionally accepted only for original STB_LOCAL. Exact original names and each individual ELF range retained. Names/visibility are not ABI or behavior equivalence.'}
