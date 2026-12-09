#!/usr/bin/env python3
"""MarkRead: native, offline Markdown reader."""
import json
import os
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, font
from pathlib import Path
from urllib.parse import urlsplit, unquote
import mistune

PARSER = mistune.create_markdown(renderer='ast', plugins=['table', 'strikethrough', 'task_lists', 'url'])
EXT = {'.md', '.markdown', '.mdown', '.mkd'}
THEMES = {
    'Light': ('#ffffff','#202936','#edf1f6','#1564b6','#dce5ef','#586779'),
    'Dark': ('#171d27','#e3eaf3','#242e3c','#8ebfff','#37465a','#a6b4c8'),
    'Sepia': ('#f8efdc','#483a2b','#efe2c8','#8a4e18','#dfcfb0','#75614b'),
}
STATE = Path(os.environ.get('XDG_STATE_HOME', str(Path.home()/'.local/state')))/'markread'/'state.json'
MAX_BYTES = 8*1024*1024

def plain(n):
    return n.get('raw','') or ''.join(plain(c) for c in n.get('children',[]))

def local_link(base, target):
    try:
        u = urlsplit(target)
        if u.scheme or u.netloc or target.startswith('//'): return None
        p = unquote(u.path)
        if '\x00' in p or (p and Path(p).is_absolute()): return None
        return ((base.parent/p).resolve() if p else base, unquote(u.fragment))
    except (ValueError, OSError): return None

def slug(text):
    return '-'.join(''.join(c.lower() for c in text if c.isalnum() or c in ' -_').split())

class Reader:
    def __init__(self, root):
        self.root = root; self.path = None; self.mtime = None; self.headings = {}; self.links = []; self.images = []; self.nodes = []; self.focus = False; self.job = None; self.writing = False
        try: self.state = json.loads(STATE.read_text(encoding='utf-8'))
        except (OSError, ValueError): self.state = {}
        if not isinstance(self.state, dict): self.state = {}
        self.theme = self.state.get('theme','Light'); self.theme = self.theme if self.theme in THEMES else 'Light'
        try: self.size = max(11,min(30,int(self.state.get('size',16))))
        except (ValueError, TypeError): self.size = 16
        if not isinstance(self.state.get('positions'),dict): self.state['positions'] = {}
        root.title('MarkRead'); root.geometry('1100x750'); root.minsize(620,400)
        self.bar = tk.Frame(root); self.bar.pack(fill='x')
        for label, cmd in [('Open',self.choose),('Folder',self.folder),('Contents',self.toggle_side),('A−',lambda:self.zoom(-1)),('A+',lambda:self.zoom(1)),('Theme',self.cycle),('Focus',self.toggle_focus),('Copy code',self.copy_code),('Bookmark',self.bookmark),('Go to bookmark',self.go_bookmark)]:
            tk.Button(self.bar,text=label,command=cmd,relief='flat',padx=8,pady=7).pack(side='left')
        self.searchbar = tk.Frame(root); self.searchbar.pack(fill='x',padx=8,pady=4)
        self.query = tk.StringVar(); tk.Label(self.searchbar,text='Find').pack(side='left'); self.entry = tk.Entry(self.searchbar,textvariable=self.query); self.entry.pack(side='left',fill='x',expand=True,padx=6); tk.Button(self.searchbar,text='Next',command=self.find,relief='flat').pack(side='left'); self.entry.bind('<Return>',lambda e:self.find()); self.query.trace_add('write',lambda *_:self.highlight())
        self.status = tk.Label(root,anchor='w',padx=10,pady=5); self.status.pack(side='bottom',fill='x')
        self.body = tk.PanedWindow(root,orient='horizontal',sashwidth=5,bd=0); self.body.pack(fill='both',expand=True)
        self.side = tk.Frame(self.body); self.body.add(self.side,width=250,minsize=120)
        tk.Label(self.side,text='DOCUMENTS',anchor='w',padx=10,pady=7).pack(fill='x'); self.files = tk.Listbox(self.side,exportselection=False,relief='flat',height=8); self.files.pack(fill='both',expand=True,padx=5); self.files.bind('<<ListboxSelect>>',self.select_file)
        tk.Label(self.side,text='CONTENTS',anchor='w',padx=10,pady=7).pack(fill='x'); self.toc = tk.Listbox(self.side,exportselection=False,relief='flat'); self.toc.pack(fill='both',expand=True,padx=5,pady=(0,6)); self.toc.bind('<<ListboxSelect>>',self.select_heading)
        self.page = tk.Frame(self.body); self.body.add(self.page,minsize=300)
        self.scroll = ttk.Scrollbar(self.page); self.scroll.pack(side='right',fill='y')
        self.text = tk.Text(self.page,wrap='word',relief='flat',bd=0,padx=42,pady=24,spacing1=3,spacing3=3,undo=False,cursor='arrow',exportselection=True,yscrollcommand=self.scrolled); self.text.pack(fill='both',expand=True); self.scroll.config(command=self.text.yview)
        self.fonts = {}; self.file_paths = []; self.toc_marks = []; self.code_blocks = []
        for seq,fn in [('<Control-o>',self.choose),('<Control-f>',lambda:self.entry.focus_set()),('<Control-plus>',lambda:self.zoom(1)),('<Control-minus>',lambda:self.zoom(-1)),('<F11>',self.toggle_focus),('<Control-r>',self.reload)]: root.bind(seq,lambda e,f=fn:(f(),'break')[1])
        root.protocol('WM_DELETE_WINDOW',self.close); self.style(); self.render(PARSER('# Welcome to MarkRead\n\nOpen a Markdown file with **Ctrl+O**, or choose a folder.\n\nRead offline. No editing, scripts, or external resource loading.'))
        root.after(1500,self.poll)
    def style(self):
        bg,fg,panel,accent,border,muted = THEMES[self.theme]
        self.root.configure(bg=panel); self.body.configure(bg=border)
        for frame in (self.bar,self.side,self.searchbar,self.page):
            frame.configure(bg=panel)
            for w in frame.winfo_children():
                if isinstance(w,(tk.Button,tk.Label,tk.Entry,tk.Listbox)):
                    w.configure(bg=panel,fg=fg,highlightthickness=0)
                    if isinstance(w,tk.Button): w.configure(activebackground=border,activeforeground=fg)
                    if isinstance(w,tk.Entry): w.configure(insertbackground=fg)
                    if isinstance(w,tk.Listbox): w.configure(selectbackground=accent,selectforeground=bg)
        self.status.configure(bg=panel,fg=muted); self.text.configure(bg=bg,fg=fg,insertbackground=fg,selectbackground=accent,selectforeground=bg)
        self.fonts={}
        def ft(key,sz,**kw): self.fonts[key]=font.Font(family=kw.pop('family','DejaVu Sans'),size=sz,**kw);return self.fonts[key]
        self.text.configure(font=ft('base',self.size))
        for n in range(1,7): self.text.tag_configure('h'+str(n),font=ft('h'+str(n),self.size+max(2,16-3*n),weight='bold'),foreground=fg,spacing1=15,spacing3=10)
        self.text.tag_configure('strong',font=ft('bold',self.size,weight='bold'));self.text.tag_configure('emphasis',font=ft('italic',self.size,slant='italic'));self.text.tag_configure('strikethrough',overstrike=True)
        mono=ft('mono',max(10,self.size-2),family='DejaVu Sans Mono');self.text.tag_configure('codespan',font=mono,background=panel,foreground=accent);self.text.tag_configure('code',font=mono,background=panel,lmargin1=12,lmargin2=12,rmargin=12);self.text.tag_configure('muted',foreground=muted);self.text.tag_configure('link',foreground=accent,underline=True);self.text.tag_configure('quote',foreground=muted,lmargin1=20,lmargin2=20);self.text.tag_configure('table',font=mono,background=panel);self.text.tag_configure('match',background='#f5cf56',foreground='#242424'); self.text.tag_raise('match')
    def insert(self,s,tags=()): self.text.insert('end-1c',s,tags)
    def render(self,nodes):
        self.nodes=nodes; self.writing=True; self.text.configure(state='normal');self.text.delete('1.0','end'); self.toc.delete(0,'end');self.headings={};self.toc_marks=[];self.code_blocks=[];self.images=[]
        for t in self.links:self.text.tag_delete(t)
        self.links=[]
        for n in nodes:self.block(n)
        self.text.configure(state='disabled'); self.writing=False;self.highlight();self.scrolled(*self.text.yview())
    def inline(self,n,tags=()):
        t=n['type']; a=n.get('attrs',{}); ch=n.get('children',[])
        if t in ('strong','emphasis','strikethrough'): 
            for c in ch:self.inline(c,tags+(t,))
        elif t=='link':
            tag='link_'+str(len(self.links));self.links.append(tag)
            for c in ch:self.inline(c,tags+('link',tag))
            self.text.tag_bind(tag,'<Button-1>',lambda e,u=a.get('url',''):self.follow(u));self.text.tag_bind(tag,'<Enter>',lambda e:self.text.configure(cursor='hand2'));self.text.tag_bind(tag,'<Leave>',lambda e:self.text.configure(cursor='arrow'))
        elif t=='image':
            target=local_link(self.path,a.get('url','')) if self.path else None
            if target:
                try:
                    p=target[0]; p.relative_to(self.path.parent); 
                    if p.suffix.lower() in ('.png','.gif') and p.is_file() and p.stat().st_size<=MAX_BYTES:
                        img=tk.PhotoImage(file=str(p)); factor=max(1,(img.width()+699)//700,(img.height()+699)//700);img=img.subsample(factor,factor);self.images.append(img);self.text.image_create('end-1c',image=img);return
                except (ValueError,OSError,tk.TclError):pass
            self.insert('[Image: '+plain(n)+']',tags+('muted',))
        elif t in ('softbreak','linebreak'):self.insert(' ' if t=='softbreak' else '\n',tags)
        elif t=='codespan':self.insert(n.get('raw',''),tags+('codespan',))
        elif ch:
            for c in ch:self.inline(c,tags)
        else:self.insert(n.get('raw',''),tags)
    def block(self,n,depth=0,tags=()):
        t=n['type'];ch=n.get('children',[]);a=n.get('attrs',{})
        if t=='heading':
            mark=self.text.index('end-1c');title=plain(n);key=slug(title);self.headings.setdefault(key,mark);self.toc_marks.append(mark);self.toc.insert('end','  '*(a['level']-1)+title)
            for c in ch:self.inline(c,tags+('h'+str(a['level']),))
            self.insert('\n\n')
        elif t in ('paragraph','block_text'):
            for c in ch:self.inline(c,tags)
            self.insert('\n' if t=='block_text' else '\n\n')
        elif t=='block_code':
            raw=n.get('raw',''); self.insert((a.get('info','') or 'CODE').split()[0]+'  ·  click to copy\n',('muted',)); start=self.text.index('end-1c'); self.insert(raw.rstrip('\n')+'\n',('code',));end=self.text.index('end-1c');self.code_blocks.append((start,end,raw)); tag='codecopy_'+str(len(self.links));self.links.append(tag);self.text.tag_add(tag,start+' -1 line',start);self.text.tag_bind(tag,'<Button-1>',lambda e,r=raw:self.clip(r));self.insert('\n')
        elif t=='list':
            for i,item in enumerate(ch,a.get('start',1)):
                marker=('☑ ' if item.get('attrs',{}).get('checked') else '☐ ') if item['type']=='task_list_item' else (str(i)+'. ' if a.get('ordered') else '• ')
                self.insert('    '*depth+marker,tags)
                for c in item.get('children',[]):self.block(c,depth+1,tags)
            if depth==0:self.insert('\n')
        elif t=='block_quote':
            for c in ch:self.block(c,depth,tags+('quote',))
        elif t=='table':
            rows=[]
            for part in ch:
                for row in ([part] if part['type']=='table_head' else part.get('children',[])):
                    rows.append([plain(c).replace('\n',' ') for c in row.get('children',[])])
            if rows:
                widths=[min(36,max(len(r[i]) if i<len(r) else 0 for r in rows)) for i in range(max(map(len,rows)))]
                for j,row in enumerate(rows):
                    self.insert(' │ '.join((row[i] if i<len(row) else '').ljust(w) for i,w in enumerate(widths))+'\n',('table',))
                    if j==0:self.insert('─┼─'.join('─'*w for w in widths)+'\n',('table',))
                self.insert('\n')
        elif t=='thematic_break':self.insert('────────────────────────\n\n',('muted',))
        elif t=='block_html':self.insert(n.get('raw','')+'\n',('muted',))
        elif t!='blank_line':
            for c in ch:self.block(c,depth,tags)
    def choose(self):
        p=filedialog.askopenfilename(filetypes=[('Markdown','*.md *.markdown *.mdown *.mkd'),('All files','*')]);
        if p:self.open(Path(p))
    def folder(self):
        p=filedialog.askdirectory();
        if p:self.populate(Path(p));
    def populate(self,folder):
        self.files.delete(0,'end');self.file_paths=[]
        try:
            for p in sorted(folder.iterdir(),key=lambda p:p.name.lower()):
                if p.is_file() and p.suffix.lower() in EXT:self.file_paths.append(p);self.files.insert('end',p.name)
        except OSError as e:messagebox.showerror('MarkRead',str(e))
    def select_file(self,e=None):
        s=self.files.curselection();
        if s:self.open(self.file_paths[s[0]])
    def select_heading(self,e=None):
        s=self.toc.curselection();
        if s:self.text.yview(self.toc_marks[s[0]])
    def open(self,path,fragment='',refresh=False):
        try:
            p=path.resolve();st=p.stat()
            if not p.is_file() or st.st_size>MAX_BYTES:raise ValueError('Not a regular file or larger than 8 MiB')
            with p.open('rb') as f: data=f.read(MAX_BYTES+1)
            if len(data)>MAX_BYTES:raise ValueError('File larger than 8 MiB')
            nodes=PARSER(data.decode('utf-8-sig'))
        except (OSError,ValueError,RecursionError) as e:messagebox.showerror('Cannot open Markdown',str(e));return False
        pos=self.text.yview()[0] if refresh else self.state['positions'].get(str(p),0); self.save();old=self.path;self.path=p;self.mtime=st.st_mtime_ns;self.root.title(p.name+' — MarkRead');self.render(nodes)
        if not old or old.parent!=p.parent:self.populate(p.parent)
        self.root.update_idletasks()
        try:self.text.yview_moveto(max(0,min(1,float(pos))))
        except (TypeError,ValueError):pass
        if fragment and fragment in self.headings:self.text.yview(self.headings[fragment])
        return True
    def follow(self,url):
        target=local_link(self.path,url) if self.path else None
        if target and target[0].suffix.lower() in EXT:
            if target[0]==self.path:
                if target[1] in self.headings:self.text.yview(self.headings[target[1]])
            else:self.open(*target)
        else:messagebox.showinfo('Link (not opened automatically)',url)
    def highlight(self):
        self.text.tag_remove('match','1.0','end');q=self.query.get()
        if not q:return
        idx='1.0'
        for _ in range(10000):
            count=tk.IntVar();at=self.text.search(q,idx,stopindex='end',nocase=True,count=count)
            if not at or not count.get():break
            idx=at+' +%dc'%count.get();self.text.tag_add('match',at,idx)
    def find(self):
        q=self.query.get()
        if not q:return
        at=self.text.search(q,self.text.index('insert +1c'),stopindex='end',nocase=True) or self.text.search(q,'1.0',stopindex='end',nocase=True)
        if at:self.text.mark_set('insert',at);self.text.see(at)
    def clip(self,s):self.root.clipboard_clear();self.root.clipboard_append(s);self.status.configure(text='Copied code')
    def copy_code(self):
        if not self.code_blocks:return
        idx=self.text.index('@0,0');chosen=next((b for b in self.code_blocks if self.text.compare(b[1],'>=',idx)),self.code_blocks[-1]);self.clip(chosen[2])
    def bookmark(self):
        if self.path:self.state.setdefault('bookmarks',{})[str(self.path)]=self.text.yview()[0];self.save();self.status.configure(text='Bookmark saved')
    def go_bookmark(self):
        if self.path:
            pos=self.state.get('bookmarks',{}).get(str(self.path))
            if pos is not None:self.text.yview_moveto(pos)
    def zoom(self,n):self.size=max(11,min(30,self.size+n));self.restyle()
    def cycle(self):self.theme=list(THEMES)[(list(THEMES).index(self.theme)+1)%len(THEMES)];self.restyle()
    def restyle(self):
        pos=self.text.yview()[0];self.style();self.root.update_idletasks();self.text.yview_moveto(pos);self.save()
    def toggle_side(self):
        if str(self.side) in self.body.panes():self.body.forget(self.side)
        else:self.body.add(self.side,before=self.page,width=250,minsize=120)
    def toggle_focus(self):
        self.focus=not self.focus
        if self.focus:self.bar.pack_forget();self.searchbar.pack_forget();self.body.forget(self.side) if str(self.side) in self.body.panes() else None
        else:self.bar.pack(before=self.body,fill='x');self.searchbar.pack(before=self.body,fill='x',padx=8,pady=4);self.body.add(self.side,before=self.page,width=250,minsize=120)
        self.root.attributes('-fullscreen',self.focus)
    def scrolled(self,first,last):
        self.scroll.set(first,last);self.status.configure(text=(self.path.name if self.path else 'MarkRead')+'  •  Read only  •  '+str(round(float(last)*100))+'%')
        if not self.writing:
            if self.job:self.root.after_cancel(self.job)
            self.job=self.root.after(350,self.save)
    def save(self):
        if self.path:self.state['positions'][str(self.path)]=self.text.yview()[0]
        self.state.update(theme=self.theme,size=self.size)
        try:
            STATE.parent.mkdir(parents=True,exist_ok=True);tmp=STATE.with_suffix('.tmp');tmp.write_text(json.dumps(self.state),encoding='utf-8');tmp.replace(STATE)
        except OSError:pass
    def reload(self):
        if self.path:self.open(self.path,refresh=True)
    def poll(self):
        if self.path:
            try:
                if self.path.stat().st_mtime_ns!=self.mtime:self.reload()
            except OSError:pass
        self.root.after(1500,self.poll)
    def close(self):self.save();self.root.destroy()

def main():
    root=tk.Tk();app=Reader(root)
    if len(sys.argv)>1:
        p=Path(sys.argv[1]).expanduser()
        if p.is_dir():app.populate(p)
        else:app.open(p)
    root.mainloop()

if __name__=='__main__':
    from redesign import main as modern_main
    modern_main()
