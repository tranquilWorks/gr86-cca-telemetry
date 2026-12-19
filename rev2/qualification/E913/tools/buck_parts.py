"""Coupled U121 candidate. This migration is relative to the December 17 population only."""
KEM="https://search.kemet.com/datasheets/KEM_C1003_C0G_SMD.pdf"
WE="https://www.we-online.com/components/products/datasheet/7443551600.pdf"
TDK="https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no="
SVT="https://industrial.panasonic.com/cdbs/www-data/pdf/AAB8000/ast-ind-134270.pdf"
TNPW="https://www.vishay.com/docs/28758/tnpw_e3.pdf"
YAG="https://yageogroup.com/component-documentation/download/specsheet/"
OLD={
    "C102":"0603B472K101CT","C103":"GRM32EC72A106KE05L","C129":"GRM32EC72A106KE05L",
    "C125":"FN18N222F500PBG","C126":"0603N561F500CT","C131":"10SVPE220M","C136":"10SVPE220M",
    "L121":"SRP1265A-150M","R121":"TD03G3482BT","R122":"RT0805BRD071K33L","R123":"RT0603BRD0715K8L",
    "R124":"RT0603BRD0743K2L","R129":"CRCW060322K0FKEA","R134":"RT0603BRD0710KL","R137":"CRCW0603120RFKEA",
}
# A C code identifies an exact public catalog lead. Factory availability and an assigned
# Global intake identifier must be confirmed on the returned documents.
FRONT=("C3225X7R2A225K230AB","C2167827","TDK","2.2u /100V X7R 10%","2.2u 100V",TDK)
BULK=("16SVT100M","C3275681","Panasonic","100u /16V POLYMER","100u 16V",SVT)
DESIGN={
    "C102":("C1608C0G2A682J080AC","C2183110","TDK","6.8n /100V C0G 5%","6.8n 100V",TDK),
    "C103":FRONT,"C129":FRONT,
    "C125":("C0603C153G4GACTU","C26232255","KEMET","15n /16V C0G 2%","15n C0G",KEM),
    "C126":("C0603C103F3GACTU","C2167903","KEMET","10n /25V C0G 1%","10n C0G",KEM),
    "C131":BULK,"C136":BULK,
    "L121":("7443551600","C6089378","Würth Elektronik","6u /20%","6uH",WE),
    "R121":("RT0603BRD0723K7L","C861245","YAGEO","23.7k /0.1%","23.7k 0.1%",YAG),
    "R122":("TNPW080522K0BEEA","C4238160","Vishay","22k /0.1% 25ppm","22k 0.1%",TNPW),
    "R123":("TNPW0603261KBEEA","C4253339","Vishay","261k /0.1% 25ppm","261k 0.1%",TNPW),
    "R124":("RT0603BRD078K45L","C861590","YAGEO","8.45k /0.1%","8.45k 0.1%",YAG),
    "R129":("RT0603BRD075K11L","C705788","YAGEO","5.11k /0.1%","5.11k 0.1%",YAG),
    "R134":("RT0603BRD0711KL","C728581","YAGEO","11k /0.1%","11k 0.1%",YAG),
    "R137":("RT0603BRD07390RL","C861365","YAGEO","390R /0.1%","390R 0.1%",YAG),
}
GLOBAL_FIRST={"C125","R122","R123"}
NOTES={
    "C102":"Main gate slew. Verify the effective 6.8 nF and the complete startup waveform through F101.",
    "C103":"Protected feed. Keep 100 V, 2.2 uF at C103 and C129 with two 10 uF input capacitors at U121.",
    "C129":"Local input. Inspect C121, C122, C123 and C129 together. Confirm VIN ringing with the actual loom.",
    "C125":"Ripple generator with R124. C0G, 15 nF, 2 percent. Verify FB ripple with a low capacitance probe.",
    "C126":"AC coupling to U121 FB. Use the same 10 nF C0G part as C130 and C134.",
    **dict.fromkeys(("C131","C136"),"OS-CON SVT C65 100 uF. Positive pin 1 to 5V_SOURCE. Negative stripe at its own 33 milliohm leg. Inspect before power."),
    "L121":"WE-HCI 1365 shielded. 6 uH, DCR max 9.24 milliohm at 20 C. 14 A typical at 30 percent droop. Measure ripple and temperature.",
    "R121":"U121 on-time. 23.7k 25 ppm/K. Confirm regulated frequency, minimum off-time and clipping at full load.",
    "R122":"TNPW 22k from U122 anode to U121 FB. Inspect both divider parts before enabling power.",
    "R123":"TNPW 261k from U121 FB to 5V_SOURCE. Test leakage and do not power with either divider part absent.",
    "R124":"8.45k ripple injection. Verify at 8 V and 16 V with C125 and C126.",
    "R129":"5.11k shunt preload. Check 4.096 V reference regulation at temperature.",
    "R134":"11k U123 sense return. Check release, fault and hysteresis with R133.",
    "R137":"390 ohm reference return. Inspect R122 and R123 before power.",
}


def apply(preferred,chosen,check):
    check(OLD.keys()==DESIGN.keys()==NOTES.keys(),"input revision")
    for ref,(mpn,code,maker,value,drawing,sheet) in DESIGN.items():
        row=preferred[ref]
        check(row["MPN"]==OLD[ref] and row["Designator"]==ref,ref)
        chosen[ref]={**row,"Comment":value,"Manufacturer":maker,"MPN":mpn,"LCSC Part #":code}
    check(all(chosen["C126"][k]==preferred["C130"][k] for k in ("Comment","Manufacturer","MPN","LCSC Part #")),"C126")
