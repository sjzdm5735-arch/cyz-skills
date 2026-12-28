import pathlib
from h3_prompt_check import check
p=pathlib.Path(__file__).resolve().parents[1]/"examples"/"h3-text-draft.txt"
base=p.read_text(encoding="utf-8")
assert check(base,"T2VA",10)["shots"]==2
for mode,prefix,n in [("I2VA","Picture 1 at 0.00",1),("L2VA","Picture 1 at 10.00",1),("FL2VA","Picture 1 at 0.00; Picture 2 at 10.00",2)]:
 assert check(prefix+"\n\n"+base,mode,10,n)["production_authorized"] is False
ref="subject_definitions: <Subject 1> is the planned subject, anchored by <Picture 1>.\nsummary: Fictional subject.\nretention_analysis: <Picture 1> used for appearance only.\ndetailed_description: [Shot 1] <Subject 1> pauses.\noverall_soundscape: A quiet room.\nnon_diegetic_music: N/A"
assert check(ref,"Ref2VA",5,1)["shots"]==1
bad=[(base,"T2VA",3,0),(base,"T2VA",16,0),(base,"I2VA",10,1),(base.replace("00:07.000","00:10.000"),"T2VA",10,0),(base.replace("[Shot 2]","[Shot 3]"),"T2VA",10,0),(base.replace("</d>",""),"T2VA",10,0),(base.replace("A softly","<Picture 1> A softly"),"T2VA",10,0),(base.replace("overall_soundscape","sound"),"T2VA",10,0),(ref,"Ref2VA",5,0),(ref+" <Subject 2>","Ref2VA",5,1),(ref,"Ref2VA",5,10),(base,"FL2VA",10,2)]
for args in bad:
 try:check(*args)
 except ValueError:pass
 else:raise AssertionError(args[1:])
print("PASS: 5 mode shapes + 12 rejection assertions; offline only")
