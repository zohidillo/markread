"""Native reader presentation layer; Markdown parsing and storage remain in markread."""
import tkinter as tk
from tkinter import ttk, font
from pathlib import Path
from markread import Reader, THEMES, PARSER, slug, plain
from pygments import lex
from pygments.lexers import get_lexer_by_name
from pygments.token import Token
from pygments.util import ClassNotFound

PALETTES = {
    'Dark': dict(bg='#151b25', fg='#dce5f2', chrome='#202735', side='#1b2230', panel='#232d3d', header='#2b3749', border='#354255', accent='#8ab8ff', selected='#314866', muted='#94a5bd', title='#f1f5fb', green='#9cdbaf', orange='#f3c98b', purple='#c7a9fa'),
    'Light': dict(bg='#ffffff', fg='#344054', chrome='#f8fafc', side='#f4f6fa', panel='#f0f4f9', header='#e5ebf3', border='#d9e0ea', accent='#215db0', selected='#dbe8fa', muted='#61738a', title='#172337', green='#21734b', orange='#8a4b09', purple='#7951a8'),
    'Sepia': dict(bg='#fbf4e6', fg='#4f4334', chrome='#f2e8d5', side='#f4ead8', panel='#efe5d2', header='#e7dac2', border='#dcd0b9', accent='#885522', selected='#e8d9bf', muted='#806d55', title='#3d3123', green='#426a42', orange='#915627', purple='#855d8c'),
}

class ModernReader(Reader):
    def __init__(self, root):
        self.ready = False
        super().__init__(root)
        # Preserve saved settings; new installations start with the dark reading theme.
        if 'theme' not in self.state: self.theme = 'Dark'
        root.geometry('1200x800'); root.minsize(760,480)
        self.ready = True
        self.widgets = []
        for frame in (self.bar, self.searchbar):
            for child in frame.winfo_children(): child.destroy()
        for child in self.side.winfo_children():
            if child not in (self.files,self.toc): child.destroy()
        self.files.pack_forget(); self.toc.pack_forget()
        self.bar.pack_configure(ipady=0)
        self.brand = self.label(self.bar,'◆  MarkRead', 'brand', side='left', padx=(18,18), pady=12)
        self.button(self.bar,'Open file',self.choose,side='left')
        self.button(self.bar,'Folder',self.folder,side='left')
        self.button(self.bar,'Sidebar',self.toggle_side,side='left')
        self.button(self.bar,'Focus',self.toggle_focus,side='right',padx=(2,14))
        self.theme_button=self.button(self.bar,self.theme,self.cycle,side='right')
        self.button(self.bar,'A+',lambda:self.zoom(1),side='right')
        self.button(self.bar,'A−',lambda:self.zoom(-1),side='right')
        self.button(self.bar,'Find',self.show_search,side='right')
        self.searchbar.pack_forget()
        self.label(self.searchbar,'FIND IN DOCUMENT','section',side='left',padx=12)
        self.entry=tk.Entry(self.searchbar,textvariable=self.query,relief='flat',bd=0,font=('DejaVu Sans',-14))
        self.entry.pack(side='left',fill='x',expand=True,ipady=7,padx=6,pady=6)
        self.entry.bind('<Return>',lambda e:self.find())
        self.button(self.searchbar,'Next',self.find,side='left'); self.button(self.searchbar,'Close',self.hide_search,side='right',padx=10)
        self.sep=tk.Frame(root,height=1); self.sep.pack(before=self.body,fill='x')
        self.folder_title=self.label(self.side,'LIBRARY','section',fill='x',padx=18,pady=(19,8))
        self.folder_name=self.label(self.side,'Open a folder','side_title',fill='x',padx=18,pady=(0,10))
        self.files.pack(fill='both',expand=True,padx=10,pady=(0,10)); self.files.configure(height=7,activestyle='none',selectborderwidth=0,bd=0)
        self.side_rule=tk.Frame(self.side,height=1); self.side_rule.pack(fill='x',padx=16,pady=7)
        self.label(self.side,'ON THIS PAGE','section',fill='x',padx=18,pady=(9,10))
        self.toc.pack(fill='both',expand=True,padx=10,pady=(0,12)); self.toc.configure(activestyle='none',selectborderwidth=0,bd=0)
        self.bottom_side=tk.Frame(self.side); self.bottom_side.pack(fill='x',padx=10,pady=(0,14))
        self.button(self.bottom_side,'Bookmark',self.bookmark,side='left'); self.button(self.bottom_side,'Go to saved',self.go_bookmark,side='left')
        self.docbar=tk.Frame(self.page); self.docbar.pack(before=self.text,fill='x',padx=0)
        self.crumb=self.label(self.docbar,'LIBRARY  /  WELCOME','crumb',side='left',padx=28,pady=16)
        self.button(self.docbar,'Copy code',self.copy_code,side='right',padx=12)
        self.doc_rule=tk.Frame(self.page,height=1); self.doc_rule.pack(before=self.text,fill='x')
        self.status.destroy(); self.footer=tk.Frame(root); self.footer.pack(side='bottom',fill='x',before=self.body)
        self.status=tk.Label(self.footer,anchor='w',bd=0); self.status.pack(side='left',fill='x',expand=True,padx=14,pady=5)
        self.progress=tk.Canvas(self.footer,width=110,height=5,bd=0,highlightthickness=0); self.progress.pack(side='right',padx=(0,16),pady=12)
        self.percent=self.label(self.footer,'0%','small',side='right',padx=8)
        self.text.configure(pady=27,spacing1=2,spacing3=2,highlightthickness=0)
        self.page.bind('<Configure>',self.resize_page)
        root.bind('<Control-f>',lambda e:(self.show_search(),'break')[1]); root.bind('<Escape>',lambda e:self.escape())
        root.bind('<Control-0>',lambda e:self.reset_zoom())
        self.style(); self.render(PARSER('# Your reading space\n\nOpen a Markdown file or choose a folder to start reading.\n\n## Made for focused reading\n\n**Ctrl + O**  —  Open a file\n\n**Ctrl + F**  —  Find in the document\n\n**F11**  —  Distraction-free mode\n\n---\n\nYour files stay on your computer. MarkRead never edits them.'))
        self.root.after_idle(lambda:self.body.sash_place(0,252,0))
    def label(self,parent,text,role,**pack):
        w=tk.Label(parent,text=text,anchor='w',bd=0); self.widgets.append((w,role)); w.pack(**pack); return w
    def button(self,parent,text,cmd,side='left',padx=2):
        w=tk.Button(parent,text=text,command=cmd,relief='flat',bd=0,highlightthickness=0,padx=10,pady=7,cursor='hand2',takefocus=True)
        self.widgets.append((w,'button'));w.pack(side=side,padx=padx,pady=5)
        w.bind('<Enter>',lambda e:w.configure(bg=self.colors['header'])); w.bind('<Leave>',lambda e:w.configure(bg=self.surface(parent)))
        return w
    def surface(self,parent):
        return self.colors['side'] if parent in (self.side,self.bottom_side) else self.colors['chrome'] if parent in (self.bar,self.searchbar,self.footer,self.docbar) else self.colors['bg']
    def style(self):
        if not self.ready: return super().style()
        p=self.colors=PALETTES[self.theme]; self.root.configure(bg=p['border']); self.body.configure(bg=p['border'],sashwidth=3)
        for frame in (self.bar,self.searchbar,self.docbar,self.footer):frame.configure(bg=p['chrome'])
        for frame in (self.side,self.bottom_side):frame.configure(bg=p['side'])
        self.page.configure(bg=p['bg']); self.sep.configure(bg=p['border']);self.side_rule.configure(bg=p['border']);self.doc_rule.configure(bg=p['border'])
        for w,role in self.widgets:
            size,weight={'brand':(19,'bold'),'section':(11,'bold'),'side_title':(15,'bold'),'crumb':(12,'bold'),'small':(12,'normal'),'button':(13,'normal')}[role]
            w.configure(bg=self.surface(w.master),fg=p['title'] if role in ('brand','side_title') else p['muted'] if role in ('section','crumb','small') else p['fg'],font=('DejaVu Sans',-size,weight))
            if role=='button':w.configure(activebackground=p['selected'],activeforeground=p['title'])
        self.theme_button.configure(text=self.theme)
        for w in (self.files,self.toc):w.configure(bg=p['side'],fg=p['fg'],font=('DejaVu Sans',-13),highlightthickness=0,selectbackground=p['selected'],selectforeground=p['title'])
        self.entry.configure(bg=p['panel'],fg=p['fg'],insertbackground=p['fg'],selectbackground=p['selected'],highlightthickness=1,highlightbackground=p['border'],highlightcolor=p['accent'])
        self.status.configure(bg=p['chrome'],fg=p['muted'],font=('DejaVu Sans',-12),anchor='w')
        style=ttk.Style(self.root);style.theme_use('clam');style.configure('Reader.Vertical.TScrollbar',background=p['border'],troughcolor=p['bg'],bordercolor=p['bg'],arrowcolor=p['muted'],lightcolor=p['border'],darkcolor=p['border'],width=10,arrowsize=9);self.scroll.configure(style='Reader.Vertical.TScrollbar')
        self.text.configure(bg=p['bg'],fg=p['fg'],insertbackground=p['fg'],selectbackground=p['selected'],selectforeground=p['title'])
        self.fonts={}
        def ft(key,size,weight='normal',family='DejaVu Sans',slant='roman'):
            self.fonts[key]=font.Font(family=family,size=-size,weight=weight,slant=slant);return self.fonts[key]
        self.text.configure(font=ft('base',self.size))
        for level in range(1,7):self.text.tag_configure('h'+str(level),font=ft('h'+str(level),self.size+{1:17,2:9,3:5,4:3,5:1,6:0}[level],'bold'),foreground=p['title'],spacing1=16 if level>1 else 3,spacing3=8)
        self.text.tag_configure('strong',font=ft('bold',self.size,'bold'),foreground=p['title']); self.text.tag_configure('emphasis',font=ft('italic',self.size,slant='italic'));self.text.tag_configure('strikethrough',overstrike=True)
        mono=ft('mono',max(12,self.size-2),family='DejaVu Sans Mono')
        self.text.tag_configure('codespan',font=mono,background=p['panel'],foreground=p['accent'])
        self.text.tag_configure('code',font=mono,background=p['panel'],foreground=p['fg'],lmargin1=16,lmargin2=16,rmargin=16,spacing1=1,spacing3=1)
        self.text.tag_configure('codehead',font=ft('codehead',12,'bold'),background=p['header'],foreground=p['accent'],lmargin1=16,lmargin2=16,rmargin=16,spacing1=8,spacing3=8)
        self.text.tag_configure('codepad',background=p['panel'],font=ft('pad',5),lmargin1=16,rmargin=16)
        for key,color in [('kw','purple'),('string','green'),('number','orange'),('comment','muted'),('name','accent')]:self.text.tag_configure('syn_'+key,foreground=p[color])
        self.text.tag_configure('muted',foreground=p['muted']); self.text.tag_configure('link',foreground=p['accent'],underline=True)
        self.text.tag_configure('quote',foreground=p['accent'],background=p['panel'],lmargin1=18,lmargin2=18,rmargin=12,spacing1=5,spacing3=5)
        self.text.tag_configure('table',font=mono,background=p['panel'],spacing1=3,spacing3=3);self.text.tag_configure('match',background='#f5cf56',foreground='#242424');self.text.tag_raise('match')
        self.resize_page();self.scrolled(*self.text.yview())
    def resize_page(self,event=None):
        width=self.page.winfo_width();pad=max(24,min(180,(width-760)//2))
        self.text.configure(padx=pad)
    def block(self,n,depth=0,tags=()):
        if not self.ready or n['type']!='block_code':return super().block(n,depth,tags)
        raw=n.get('raw','');lang=(n.get('attrs',{}).get('info','') or 'text').split()[0]
        head=self.text.index('end-1c');self.insert('  '+lang.upper()+'   /   Copy code\n',('codehead',)); start=self.text.index('end-1c')
        try:
            lexer=get_lexer_by_name(lang,stripnl=False,ensurenl=False)
            for token,value in lex(raw.rstrip('\n')+'\n',lexer):
                key=next((k for t,k in ((Token.Keyword,'kw'),(Token.String,'string'),(Token.Number,'number'),(Token.Comment,'comment'),(Token.Name.Function,'name'),(Token.Name.Builtin,'name')) if token in t),None)
                self.insert(value,('code',)+(('syn_'+key,) if key else ()))
        except ClassNotFound:self.insert(raw.rstrip('\n')+'\n',('code',))
        end=self.text.index('end-1c');self.code_blocks.append((start,end,raw)); tag='codecopy_'+str(len(self.links));self.links.append(tag);self.text.tag_add(tag,head,start);self.text.tag_bind(tag,'<Button-1>',lambda e,r=raw:self.clip(r));self.text.tag_bind(tag,'<Enter>',lambda e:self.text.configure(cursor='hand2'));self.text.tag_bind(tag,'<Leave>',lambda e:self.text.configure(cursor='arrow'));self.insert('\n',('codepad',));self.insert('\n')
    def populate(self,folder):
        super().populate(folder)
        if self.ready:self.folder_name.configure(text=folder.name or str(folder))
    def open(self,path,fragment='',refresh=False):
        ok=super().open(path,fragment,refresh)
        if ok and self.ready:
            self.crumb.configure(text=self.path.parent.name.upper()+'  /  '+self.path.name)
            self.files.selection_clear(0,'end')
            if self.path in self.file_paths:
                i=self.file_paths.index(self.path);self.files.selection_set(i);self.files.see(i)
        return ok
    def select_file(self,e=None):
        s=self.files.curselection()
        if s and self.file_paths[s[0]]!=self.path:self.open(self.file_paths[s[0]])
    def show_search(self):
        if self.focus:self.toggle_focus()
        if not self.searchbar.winfo_manager():self.searchbar.pack(before=self.sep,fill='x')
        self.entry.focus_set();self.entry.selection_range(0,'end')
    def hide_search(self):self.query.set('');self.searchbar.pack_forget();self.text.focus_set()
    def escape(self):
        if self.focus:self.toggle_focus()
        elif self.searchbar.winfo_manager():self.hide_search()
    def reset_zoom(self):self.size=16;self.restyle()
    def toggle_focus(self):
        if not self.ready:return super().toggle_focus()
        if not self.focus:self.had_side=str(self.side) in self.body.panes();self.had_search=bool(self.searchbar.winfo_manager());self.bar.pack_forget();self.searchbar.pack_forget();self.sep.pack_forget();self.docbar.pack_forget();self.doc_rule.pack_forget();self.footer.pack_forget();self.body.forget(self.side) if self.had_side else None
        else:
            self.sep.pack(before=self.body,fill='x');self.bar.pack(before=self.sep,fill='x');self.doc_rule.pack(before=self.text,fill='x');self.docbar.pack(before=self.doc_rule,fill='x');self.footer.pack(side='bottom',fill='x',before=self.body)
            if self.had_side:self.body.add(self.side,before=self.page,width=252,minsize=120)
            if self.had_search:self.searchbar.pack(before=self.sep,fill='x')
        self.focus=not self.focus;self.root.attributes('-fullscreen',self.focus)
    def scrolled(self,first,last):
        super().scrolled(first,last)
        if not self.ready or not hasattr(self,'progress'):return
        pct=round(float(last)*100);p=self.colors;self.percent.configure(text=f'{pct}%');self.progress.configure(bg=p['border']);self.progress.delete('all');self.progress.create_rectangle(0,0,110*float(last),5,fill=p['accent'],width=0)
        self.status.configure(text=(self.path.name if self.path else 'MarkRead')+'   ·   Read only   ·   UTF-8')

def main():
    import sys
    root=tk.Tk();app=ModernReader(root)
    if len(sys.argv)>1:
        p=Path(sys.argv[1]).expanduser()
        if p.is_dir():
            app.populate(p)
            if app.file_paths:app.open(app.file_paths[0])
        else:app.open(p)
    root.mainloop()

if __name__=='__main__':main()
