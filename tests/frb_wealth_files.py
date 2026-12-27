"""Small copies of the Board's wealth files. The rows are real, read on 2026-12-24.

The detail files are cut to the columns that are read.
"""

import io
import zipfile

FILES = {
    "dfa-networth-levels.csv": """Date,Category,Net worth,Assets,Real estate,Consumer durables,Corporate equities and mutual fund shares,DB pension entitlements,DC pension entitlements,Unincorporated businesses,Other assets,Liabilities,Home mortgages,Consumer credit,Other liabilities
2025:Q3,TopPt1,21395391,21575319,1855009,356752,12046986,11030,152893,4554796,2597852,179927,99111,11331,69485
2025:Q3,RemainingTop1,27037499,27634938,3558924,818997,13723486,509454,1367510,3591663,4064904,597439,389590,68319,139530
2025:Q3,Next9,65245338,68427404,14070930,1616831,22337496,6204229,7636028,5051190,11510701,3182066,2612428,354534,215104
2025:Q3,Next40,53027669,62797004,23272390,3824319,6282348,10926811,6220768,2932338,9338031,9769336,7372126,2029707,367503
2025:Q3,Bottom50,4214785,10224831,5492681,1865103,247185,492152,640719,239925,1247066,6010047,3214207,2575734,220106
2026:Q2,TopPt1,24237854,24428490,1934653,379765,14530360,10787,170498,4701035,2701392,190636,103138,11793,75705
2026:Q2,RemainingTop1,30309024,30922994,3644404,875896,16530924,530964,1441436,3682039,4217331,613970,384859,68230,160881
2026:Q2,Next9,72435087,75703916,14529590,1672495,27608678,6383727,8313782,5197246,11998397,3268829,2656592,359928,252309
2026:Q2,Next40,55771980,65841827,23981395,4049182,7380818,11085988,6705432,2981697,9657315,10069847,7541851,2068648,459348
2026:Q2,Bottom50,4575975,10712012,5727869,1974082,292975,498433,683389,240745,1294519,6136036,3294870,2614294,226872
2026:Q3,TopPt1,23961593,24154353,1938465,381460,14284954,10686,169694,4685366,2683728,192760,104798,12304,75658
2026:Q3,RemainingTop1,29977452,30591450,3638462,876619,16253319,536624,1435039,3670347,4181041,613998,383189,68482,162327
2026:Q3,Next9,71782871,75079645,14442993,1721204,27093217,6426616,8302634,5180299,11912682,3296774,2677899,365987,252888
2026:Q3,Next40,55607690,65775593,23972410,4109094,7270665,11111951,6694650,2972802,9644021,10167903,7611267,2092658,463978
2026:Q3,Bottom50,4666605,10874762,5851651,2012012,288408,499322,681441,240103,1301825,6208156,3335723,2646476,225957
""",
    "dfa-networth-shares.csv": """Date,Category,Net worth,Assets,Real estate,Consumer durables,Corporate equities and mutual fund shares,DB pension entitlements,DC pension entitlements,Unincorporated businesses,Other assets,Liabilities,Home mortgages,Consumer credit,Other liabilities
2025:Q3,TopPt1,12.5,11.3,3.8,4.2,22,0.1,1,27.8,9,0.9,0.7,0.2,6.9
2025:Q3,RemainingTop1,15.8,14.5,7.4,9.7,25.1,2.8,8.5,21.9,14.1,3,2.8,1.4,13.8
2025:Q3,Next9,38.2,35.9,29.2,19.1,40.9,34.2,47.7,30.9,40,16.1,19.1,7,21.3
2025:Q3,Next40,31,32.9,48.2,45.1,11.5,60.2,38.8,17.9,32.5,49.5,53.9,40.3,36.3
2025:Q3,Bottom50,2.5,5.4,11.4,22,0.5,2.7,4,1.5,4.3,30.4,23.5,51.1,21.8
2026:Q2,TopPt1,12.9,11.8,3.9,4.2,21.9,0.1,1,28,9,0.9,0.7,0.2,6.4
2026:Q2,RemainingTop1,16.2,14.9,7.3,9.8,24.9,2.9,8.3,21.9,14.1,3,2.8,1.3,13.7
2026:Q2,Next9,38.7,36.5,29.2,18.7,41.6,34.5,48,30.9,40.2,16.1,19,7,21.5
2026:Q2,Next40,29.8,31.7,48.1,45.2,11.1,59.9,38.7,17.7,32.3,49.7,53.9,40.4,39.1
2026:Q2,Bottom50,2.4,5.2,11.5,22.1,0.4,2.7,3.9,1.4,4.3,30.3,23.6,51,19.3
2026:Q3,TopPt1,12.9,11.7,3.9,4.2,21.9,0.1,1,28,9,0.9,0.7,0.2,6.4
2026:Q3,RemainingTop1,16.1,14.8,7.3,9.6,24.9,2.9,8.3,21.9,14.1,3,2.7,1.3,13.7
2026:Q3,Next9,38.6,36.4,29,18.9,41.6,34.6,48,30.9,40.1,16.1,19,7.1,21.4
2026:Q3,Next40,29.9,31.9,48.1,45.2,11.2,59.8,38.7,17.7,32.4,49.6,53.9,40.4,39.3
2026:Q3,Bottom50,2.5,5.3,11.7,22.1,0.4,2.7,3.9,1.4,4.4,30.3,23.6,51,19.1
""",
    "dfa-networth-levels-detail.csv": """Date,Category,Household count,Minimum Wealth Cutoff
2025:Q3,TopPt1,136524,52140083
2025:Q3,RemainingTop1,1212697,13887521
2025:Q3,Next9,12141648,2788423
2025:Q3,Next40,53972782,264465
2025:Q3,Bottom50,67500067,
2026:Q2,TopPt1,136392,
2026:Q2,RemainingTop1,1211518,
2026:Q2,Next9,12129849,
2026:Q2,Next40,53920332,
2026:Q2,Bottom50,67434472,
2026:Q3,TopPt1,136042,
2026:Q3,RemainingTop1,1208408,
2026:Q3,Next9,12098710,
2026:Q3,Next40,53781912,
2026:Q3,Bottom50,67261359,
""",
    "dfa-income-levels.csv": """Date,Category,Net worth,Assets,Real estate,Consumer durables,Corporate equities and mutual fund shares,DB pension entitlements,DC pension entitlements,Unincorporated businesses,Other assets,Liabilities,Home mortgages,Consumer credit,Other liabilities
2026:Q3,pct99to100,43498382,44710715,5357648,766903,24339446,486895,1533712,6687088,5539022,1212333,756370,59890,396073
2026:Q3,pct80to99,87553177,96079729,21193429,3374142,31842837,7891837,10409288,7184392,14183804,8526553,6667099,1420570,438884
2026:Q3,pct60to80,27314572,32443733,10051186,2038962,5782383,5255643,3234668,1208475,4872417,5129161,3394021,1628705,106435
2026:Q3,pct40to60,15842446,18892568,6844230,1460065,1824859,3404176,1604088,927623,2827527,3050122,2017635,959609,72878
2026:Q3,pct20to40,7891374,9686895,4092964,971854,1061881,1238849,380399,428278,1512670,1795521,923601,765285,106635
2026:Q3,pct00to20,3896262,4662163,2304524,488461,339156,307799,121303,313062,787857,765901,354150,351848,59903
""",
    "dfa-income-shares.csv": """Date,Category,Net worth,Assets,Real estate,Consumer durables,Corporate equities and mutual fund shares,DB pension entitlements,DC pension entitlements,Unincorporated businesses,Other assets,Liabilities,Home mortgages,Consumer credit,Other liabilities
2026:Q3,pct99to100,23.4,21.7,10.7,8.4,37.3,2.6,8.9,39.9,18.6,5.9,5.4,1.2,33.5
2026:Q3,pct80to99,47.1,46.5,42.5,37.1,48.8,42.5,60.2,42.9,47.7,41.6,47.2,27.4,37.2
2026:Q3,pct60to80,14.7,15.7,20.2,22.4,8.9,28.3,18.7,7.2,16.4,25,24,31.4,9
2026:Q3,pct40to60,8.5,9.2,13.7,16,2.8,18.3,9.3,5.5,9.5,14.9,14.3,18.5,6.2
2026:Q3,pct20to40,4.2,4.7,8.2,10.7,1.6,6.7,2.2,2.6,5.1,8.8,6.5,14.8,9
2026:Q3,pct00to20,2.1,2.3,4.6,5.4,0.5,1.7,0.7,1.9,2.7,3.7,2.5,6.8,5.1
""",
    "dfa-income-levels-detail.csv": """Date,Category,Household count
2026:Q3,pct99to100,1344637
2026:Q3,pct80to99,25562055
2026:Q3,pct60to80,26893840
2026:Q3,pct40to60,26896650
2026:Q3,pct20to40,26895266
2026:Q3,pct00to20,26893982
""",
    "dfa-age-levels.csv": """Date,Category,Net worth,Assets,Real estate,Consumer durables,Corporate equities and mutual fund shares,DB pension entitlements,DC pension entitlements,Unincorporated businesses,Other assets,Liabilities,Home mortgages,Consumer credit,Other liabilities
2026:Q3,age70plus,66569392,68815501,14831930,2035723,24943611,6697575,3006610,5285617,12014435,2246109,1577180,470261,198668
2026:Q3,age55to69,71276652,76499109,16000707,3151648,25442259,7569169,7566050,6107822,10661454,5222457,3595957,1225798,400702
2026:Q3,age40to54,37338270,44657388,12664077,2341383,11905182,3231914,5387071,4239275,4888486,7319118,5072825,1780173,466120
2026:Q3,ageunder40,10811899,16503806,6347267,1571634,2899509,1086540,1323730,1116203,2158923,5691907,3866914,1709675,115318
""",
    "dfa-age-shares.csv": """Date,Category,Net worth,Assets,Real estate,Consumer durables,Corporate equities and mutual fund shares,DB pension entitlements,DC pension entitlements,Unincorporated businesses,Other assets,Liabilities,Home mortgages,Consumer credit,Other liabilities
2026:Q3,age70plus,35.8,33.3,29.8,22.4,38.3,36,17.4,31.6,40.4,11,11.2,9.1,16.8
2026:Q3,age55to69,38.3,37,32.1,34.6,39,40.7,43.8,36.5,35.9,25.5,25.5,23.6,33.9
2026:Q3,age40to54,20.1,21.6,25.4,25.7,18.3,17.4,31.2,25.3,16.4,35.7,35.9,34.3,39.5
2026:Q3,ageunder40,5.8,8,12.7,17.3,4.4,5.8,7.7,6.7,7.3,27.8,27.4,33,9.8
""",
    "dfa-age-levels-detail.csv": """Date,Category,Household count
2026:Q3,age70plus,30321258
2026:Q3,age55to69,34179034
2026:Q3,age40to54,32037952
2026:Q3,ageunder40,37948187
""",
    "dfa-generation-levels.csv": """Date,Category,Net worth,Assets,Real estate,Consumer durables,Corporate equities and mutual fund shares,DB pension entitlements,DC pension entitlements,Unincorporated businesses,Other assets,Liabilities,Home mortgages,Consumer credit,Other liabilities
2026:Q3,Silent,17917784,18242139,3749410,482970,7348238,1389363,713514,1143318,3415327,324356,232402,43741,48213
2026:Q3,BabyBoom,96441167,101004851,21105105,3645608,34727549,10843984,6958428,7836207,15887970,4563684,3175390,1052881,335413
2026:Q3,GenX,50957809,58164602,14301137,2575915,17391714,4602381,7050094,5455229,6788132,7206793,4903853,1710313,592627
2026:Q3,Millennial,20679452,29064211,10688329,2395894,5723061,1749471,2561422,2314163,3631870,8384759,5801231,2378972,204556
""",
    "dfa-generation-shares.csv": """Date,Category,Net worth,Assets,Real estate,Consumer durables,Corporate equities and mutual fund shares,DB pension entitlements,DC pension entitlements,Unincorporated businesses,Other assets,Liabilities,Home mortgages,Consumer credit,Other liabilities
2026:Q3,Silent,9.6,8.8,7.5,5.3,11.3,7.5,4.1,6.8,11.5,1.6,1.6,0.8,4.1
2026:Q3,BabyBoom,51.9,48.9,42.3,40.1,53.3,58.3,40.3,46.8,53.5,22.3,22.5,20.3,28.4
2026:Q3,GenX,27.4,28.2,28.7,28.3,26.7,24.8,40.8,32.6,22.8,35.2,34.7,33,50.2
2026:Q3,Millennial,11.1,14.1,21.4,26.3,8.8,9.4,14.8,13.8,12.2,40.9,41.1,45.9,17.3
""",
    "dfa-generation-levels-detail.csv": """Date,Category,Household count
2026:Q3,Silent,7389123
2026:Q3,BabyBoom,43141683
2026:Q3,GenX,33476679
2026:Q3,Millennial,50479186
""",
    "dfa-education-levels.csv": """Date,Category,Net worth,Assets,Real estate,Consumer durables,Corporate equities and mutual fund shares,DB pension entitlements,DC pension entitlements,Unincorporated businesses,Other assets,Liabilities,Home mortgages,Consumer credit,Other liabilities
2026:Q3,College,137259151,150311442,32495751,5037295,53539541,11354641,12958606,12513773,22411835,13052291,9292068,2803531,956692
2026:Q3,SomeCollege,27817450,31814988,9642873,1983021,6496717,4512362,2971135,1925040,4283840,3997539,2694397,1241956,61186
2026:Q3,HS,17642582,20549647,6471076,1716715,3987229,2394397,1245192,1998448,2736590,2907065,1803392,956902,146771
2026:Q3,NoHS,3277030,3799726,1234281,363355,1167075,323799,108527,311656,291032,522696,323019,183517,16160
""",
    "dfa-education-shares.csv": """Date,Category,Net worth,Assets,Real estate,Consumer durables,Corporate equities and mutual fund shares,DB pension entitlements,DC pension entitlements,Unincorporated businesses,Other assets,Liabilities,Home mortgages,Consumer credit,Other liabilities
2026:Q3,College,73.8,72.8,65.2,55.4,82.1,61.1,75,74.7,75.4,63.7,65.8,54.1,81
2026:Q3,SomeCollege,15,15.4,19.3,21.8,10,24.3,17.2,11.5,14.4,19.5,19.1,23.9,5.2
2026:Q3,HS,9.5,10,13,18.9,6.1,12.9,7.2,11.9,9.2,14.2,12.8,18.5,12.4
2026:Q3,NoHS,1.8,1.8,2.5,4,1.8,1.7,0.6,1.9,1,2.6,2.3,3.5,1.4
""",
    "dfa-education-levels-detail.csv": """Date,Category,Household count
2026:Q3,College,55672508
2026:Q3,SomeCollege,35172221
2026:Q3,HS,32594539
2026:Q3,NoHS,11047167
""",
    "dfa-race-levels.csv": """Date,Category,Net worth,Assets,Real estate,Consumer durables,Corporate equities and mutual fund shares,DB pension entitlements,DC pension entitlements,Unincorporated businesses,Other assets,Liabilities,Home mortgages,Consumer credit,Other liabilities
2026:Q3,White,149518184,162556324,35323762,6449376,56844596,12882952,13132502,13974608,23948528,13038140,8868665,3159440,1010035
2026:Q3,Black,6893528,8782535,2885632,635275,973252,2205171,831991,343108,908106,1889008,1157495,692226,39287
2026:Q3,Hispanic,6296332,8240207,3505039,873364,930712,765306,840682,467150,857954,1943875,1410025,517508,16342
2026:Q3,Other,23288169,26896737,8129548,1142372,6442001,2731771,2478285,1964051,4008709,3608568,2676692,816733,115143
""",
    "dfa-race-shares.csv": """Date,Category,Net worth,Assets,Real estate,Consumer durables,Corporate equities and mutual fund shares,DB pension entitlements,DC pension entitlements,Unincorporated businesses,Other assets,Liabilities,Home mortgages,Consumer credit,Other liabilities
2026:Q3,White,80.4,78.7,70.9,70.9,87.2,69.3,76,83.4,80.6,63.7,62.8,60.9,85.5
2026:Q3,Black,3.7,4.3,5.8,7,1.5,11.9,4.8,2,3.1,9.2,8.2,13.3,3.3
2026:Q3,Hispanic,3.4,4,7,9.6,1.4,4.1,4.9,2.8,2.9,9.5,10,10,1.4
2026:Q3,Other,12.5,13,16.3,12.6,9.9,14.7,14.3,11.7,13.5,17.6,19,15.7,9.8
""",
    "dfa-race-levels-detail.csv": """Date,Category,Household count
2026:Q3,White,79195726
2026:Q3,Black,17702520
2026:Q3,Hispanic,16254778
2026:Q3,Other,21333647
""",
}


def pack(files):
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return packed.getvalue()


DFA = pack(FILES)
