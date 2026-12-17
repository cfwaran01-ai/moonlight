"""Inspect a private Odoo ZIP without extracting files or displaying secrets."""
import json
import sys
from pathlib import PurePosixPath
from zipfile import ZipFile


def inspect(file):
    with ZipFile(file) as archive:
        names=set()
        for entry in archive.infolist():
            path=PurePosixPath(entry.filename)
            if (path.is_absolute() or '..' in path.parts or '\\' in entry.filename
                    or (entry.external_attr>>16)&0o170000==0o120000
                    or entry.flag_bits & 1 or path in names):
                raise ValueError('Review archive paths or encryption')
            names.add(path)
        if archive.getinfo('manifest.json').file_size>4_000_000:
            raise ValueError('Unexpected manifest size')
        manifest=json.loads(archive.read('manifest.json'))
        major=str(manifest.get('major_version') or manifest.get('version') or '').split('.')[0]
        if major!='19':
            raise ValueError('Expected Odoo 19')
        modules=manifest.get('modules')
        if not isinstance(modules,dict) or not {'base','account','point_of_sale'}<=modules.keys():
            raise ValueError('Check installed modules and database selection')
        files=[f for f in archive.infolist() if f.filename.startswith('filestore/') and not f.is_dir()]
        if not files or not archive.getinfo('dump.sql').file_size:
            raise ValueError('Missing filestore or database')
        if archive.testzip() is not None:
            raise ValueError('Bad archive CRC')
        return dict(major=major,modules=len(modules),filestore_files=len(files),
                    sql_bytes=archive.getinfo('dump.sql').file_size)


if __name__=='__main__':
    print(inspect(sys.argv[1]))
