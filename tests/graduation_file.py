"""Table 219.46 of the Digest of Education Statistics, 2023 edition, as of 2026-12-25.

Cut from https://nces.ed.gov/programs/digest/d23/tables/xls/tabn219.46.xlsx. Four of the
student groups are left out; the rest is as published. "~" stands for a line break.
"""

import io

from openpyxl import Workbook

# A few lines of nces.ed.gov/programs/digest/current_tables.asp.
LIST = b"""
<li><a href="d15/tables/dt15_219.41.asp?current=yes">Table 219.41.</a></li>
<li><a href="d23/tables/dt23_219.46.asp?current=yes">Table 219.46.</a> Public high</li>
<li><a href="d24/tables/dt24_219.40.asp?current=yes">Table 219.40.</a></li>
"""
TABLE = r"""
Table 219.46. Public high school 4-year adjusted cohort graduation rate (ACGR), by selected student characteristics and state or jurisdiction: School years 2011-12 through 2021-22
State or jurisdiction|Total, ACGR for all students ||||||||||||||||ACGR for students with selected characteristics,\1\ 2020-21|||||||||||ACGR for students with selected characteristics,\1\ 2021-22
|2011-~12||2012-~13||2013- ~14|2014-~15|2015-~16|2016-~17|2017-~18||2019-~20||2020-~21||2021-~22||Race/ethnicity||||||||English learner\3\||Economi-~cally disadvan-~taged\4\|Race/ethnicity||||||||English learner\3\||Economi-~cally disadvan-~taged\4\
|||||||||||||||||American~Indian/~Alaska~Native||Asian/Pacific Islander\5\|||Black|Hispanic|White||||American~Indian/~Alaska~Native||Asian/Pacific Islander\5\|||Black|Hispanic|White
||||||||||2018-~19|||||||||Total|Asian|Pacific Islander|||||||||Total|Asian|Pacific Islander
1|2||3||4|5|6|7|8|9||10||11|12||13||14|15|16|17|18|19|22||23|26||27|28|29|30|31|32|35||36
   United States |80|\6\|81.4|\7\|82.3|83.2|84.1|84.6|85.3|85.8|86.5|\8\|86.1|\9\|86.6|\10\|73.9|\11\|93.1|---|---|80.5|81.8|89.8|71.3||80.7|73.9|\11\|93.7|---|---|81|82.8|89.8|72.1||81.3
Alabama\12\ |75||80||86.3|89.3|87.1|89.3|90|91.7|90.6||90.7||88.2||95||96|96|>=90|88.4|88.1|92|75||86.6|88||94|95|87|85.2|83.8|90.4|68||82.6
Alaska |70||71.8||71.1|75.6|76.1|78.2|78.5|80.4|79.1||78.2||77.8||66||84|87|77|76|77|83.7|69||69.89999999999999|64||84|87|78|74|77|83.6|65||70.19999999999999
Arizona |76||75.1||75.7|77.4|79.5|78|78.7|77.8|77.3||76.4||77.3||63.9||90|91|78|70.7|72|82.89999999999999|54.800000000000004||72.3|64.9||89.3|91|77|71.89999999999999|73.4|83.3|60.4||73.3
Arkansas |84||84.9||86.9|84.9|87|88|89.2|87.6|88.8||88.4||88.2||85||89|94|78|84.5|87.5|90|84||86.5|84||88|95|74|84.7|86.7|89.8|82||85.39999999999999
California |79||80.4||81|82|83|82.7|83|84.5|84.3||83.6||87||73||93.5|94.1|82|72.5|80.5|88.2|67.10000000000001||80.4|79||94.89999999999999|95.19999999999999|85|78.60000000000001|84.7|90.60000000000001|71.8||84.6
Colorado |75||76.9||77.3|77.3|78.9|79.1|80.8|81.1|81.9||81.69999999999999||82.3||64||90|91|77|76|74.2|86.6|67.5||70.6|65||90|93|61|77|75.1|87.3|69.39999999999999||71.89999999999999
Connecticut |85||85.5||87|87.2|87.4|87.9|88.4|88.5|88.3||89.60000000000001||88.9||91||96|96|>=90|81.5|82.39999999999999|94.1|74||82.19999999999999|84||95|95|87|82|81.3|93.60000000000001|70||82.1
Delaware |80||80.4||87|85.6|85.5|86.9|86.9|89|89||80.5||87.8||83||94|94|>=50|75.7|75|85.2|61||70.8|84||96|95|>=80|85.2|82|91.5|69||81
District of Columbia|59||62.3||61.4|68.5|69.2|73.2|68.5|68.9|73||74.8||76.4||>=80||88|‡|‡|73.4|70|92|60||64|‡||‡|‡|‡|75.6|69|96|55.00000000000001||65
Florida |75||75.6||76.1|77.9|80.7|82.3|86.3|87.2|90.2||90.2||87.3||89||97.2|97.5|90|87.3|89.4|91.9|86.1||87.2|86||95.7|96.3|87|82.1|85.9|90.60000000000001|73.1||83.2
Georgia |70||71.7||72.5|78.8|79.4|80.6|81.6|82|83.8||83.7||84.1||81||93.8|---|---|81.5|77.8|86.9|65.9||80.60000000000001|77||93.8|---|---|82.19999999999999|77.8|87.4|66.2||78.60000000000001
Hawaii|81||82.4||81.8|81.6|82.7|82.7|84.5|85.2|86.3||86||86||---||85.9|94|78.4|85|83|87|---||---|---||85.9|94|78.4|85|83|87|---||---
Idaho |---||---||77.3|78.9|79.7|79.7|80.7|80.8|82.2||80.10000000000001||79.9||69||83|86|75|68|71.8|82.5|61||70.1|74||82|85|72|69|73.1|81.89999999999999|65||69.6
Illinois |82||83.2||86|85.6|85.5|87|86.5|86.2|‡||‡||87.3||‡||‡|‡|‡|‡|‡|‡|‡||‡|80||95.5|95.7|86|79.5|85.1|90.5|76.8||80
Indiana |86||87||87.9|87.1|86.8|83.8|88.1|87.2|90.9||88.2||87.7||77||95|95|86|79.3|84.1|90.4|84||84.8|87||94|95|89|80.10000000000001|84.7|89.4|88||85.2
Iowa |89||89.7||90.5|90.8|91.3|91|91.4|91.6|91.8||90.2||89.9||77||90|93|64|78|81|92.60000000000001|76||82.3|81||90|93|64|77|80.2|92.7|73||82.3
Kansas |85||85.7||85.7|85.7|85.7|86.5|87.2|87.2|88.2||87.9||89.1||84||95|95|86|82|83.3|90.10000000000001|82.39999999999999||81.10000000000001|88||94|95|78|82|85.2|91|84.39999999999999||82.19999999999999
Kentucky |---||86.1||87.5|88|88.6|89.7|90.3|90.6|91.1||90.2||90.10000000000001||82||95|95|88|83.89999999999999|83.5|91.60000000000001|75||86.9|89||94|94|94|84.89999999999999|83.3|91.4|77||88.4
Louisiana|72||73.5||74.6|77.5|78.6|78.1|81.4|80.1|82.9||82.1||83.1||85||92|93|76|76.3|74.1|88.1|53||77.3|83||91|92|73|80.30000000000001|69.19999999999999|88|46||77.5
Maine |85||86.4||86.5|87.5|87|86.9|86.7|87.4|87.4||86.1||86.1||71||91|91|>=50|76|77|86.9|76||76.6|71||92|91|71|76|77|86.9|76||76.6
Maryland |84||85||86.4|87|87.6|87.7|87.1|86.9|86.8||87.2||86.3||93||96.6|96.7|92|83.3|76|93.7|60.699999999999996||79|79||96.39999999999999|96.5|88|84|72.3|93.5|56.599999999999994||77.9
Massachusetts |85||85||86.1|87.3|87.5|88.3|87.8|88|89||89.8||90.10000000000001||82||95.89999999999999|96.1|86|84.39999999999999|80.10000000000001|93.2|71.8||81.69999999999999|82||96|96.2|81|86.2|81.2|93.2|73.1||83.2
Michigan |76||77||78.6|79.8|79.7|80.2|80.6|81.4|82.1||80.5||81||70||92.30000000000001|92.7|77|67.60000000000001|74.7|84.1|72.39999999999999||68.8|71||91.9|92.30000000000001|76|70.1|74.3|84.39999999999999|72.5||69.6
Minnesota|78||79.8||81.2|81.9|82.2|82.7|83.2|83.7|83.8||83.3||83.6||53||87.1|87.4|66|70.39999999999999|69.3|88.3|64.7||70.3|55.00000000000001||86.9|87.3|60|73.5|69|88.5|65||71.1
Mississippi|75||75.5||77.6|80.80000000000001|82.3|83|84|85|87.7||88.4||88.9||87||94|94|>=80|87.3|85|89.7|65||90|91||93|94|78|87.9|85|90.3|67||90.3
Missouri |84||85.7||87.3|87.8|89|88.3|89.2|89.7|89.5||89.2||89.8||86||94|---|---|78.9|86.1|91.7|74||81.3|85||94|---|---|80.10000000000001|85.5|92.2|73||81.69999999999999
Montana|84||84.4||85.4|86|85.6|85.8|86.4|86.6|85.9||86.1||85.8||69||88|91|72|76|79|89.1|70||76.6|69||89|93|75|84|80|88.8|67||76.4
Nebraska |88||88.5||89.7|88.9|89.3|89.1|88.7|88.4|87.5||87.6||87.1||73||88|89|83|75|79.10000000000001|91.8|57.99999999999999||79.9|70||90|90|>=90|74|77|92|53||79
Nevada |63||70.7||70|71.3|73.6|80.9|83.2|84.1|82.6||81.3||81.69999999999999||72||91.10000000000001|93|84|70.3|79.60000000000001|85|71.1||79|69||91|93|84|68.4|80.7|86.1|72.6||81.5
New Hampshire |86||87.3||88.1|88.1|88.2|88.9|88.8|88.4|88.1||87.1||87.7||88||92|91|>=50|75|76|88.2|65||72.2|72||95|95|>=50|79|76|88.6|68||73.3
New Jersey |86||87.5||88.6|89.7|90.1|90.5|90.9|90.6|91||88.5||85.2||88||96.5|96.6|94|81.39999999999999|82.19999999999999|92.9|72.8||82.1|85||95.89999999999999|96|90|77.8|79.3|89.1|70.3||78.7
New Mexico |70||70.3||68.5|68.6|71|71.1|73.9|75.1|76.9||76.6||---||71||89|---|---|75|75.9|80.10000000000001|74.7||72.3|---||---|---|---|---|---|---|---||---
New York |77||76.8||77.8|79.2|80.4|81.8|82.3|82.8|83.5||84.89999999999999||86.7||77||91.10000000000001|91.3|83|78.2|76.8|91|46.1||79.7|82||92.30000000000001|92.5|85|80.5|80.4|91.5|60.699999999999996||81.6
North Carolina |80||82.5||83.9|85.6|85.9|86.6|86.3|86.5|87.6||87||86.4||83||95.1|---|---|83.8|81.69999999999999|90.3|68.89999999999999||80.10000000000001|85||95.6|---|---|83.39999999999999|80.2|89.9|66.9||79.5
North Dakota|87||87.5||87.2|86.6|87.5|87.2|88.1|88.3|89||87||85.1||70||82|84|74|81|73|90.8|74||73|65||85|88|73|72|74|89.7|73||69
Ohio |81||82.2||81.8|80.7|83.5|84.2|82.1|82|84.4||85.3||86.2||79||92.30000000000001|---|---|73.5|75.6|88.7|69.6||75.4|76||94.19999999999999|---|---|75.4|76.3|89.5|71||76.8
Oklahoma|---||84.8||82.7|82.5|81.6|82.6|81.8|84.9|80.8||80||---||80.9||84|87|71|74.1|76.6|82.1|81||82.6|---||---|---|---|---|---|---|---||---
Oregon |68||68.7||72|73.8|74.8|76.7|78.7|80|82.6||80.60000000000001||81.3||67||88|92|70|73|77|82.1|64||77|69||89|92|75|74|78.7|82.5|65||80.7
Pennsylvania |84||85.5||85.3|84.8|86.1|86.6|85.9|86.5|87.4||86.7||87||76||93.60000000000001|93.7|89|75.6|74.7|91|66.9||79.5|78||94.19999999999999|94.39999999999999|85|77|76|91.10000000000001|67.5||80.10000000000001
Rhode Island |77||79.7||80.8|83.2|82.8|84.1|84|83.9|83.6||83.7||83.3||76||88|88|>=50|82|76.7|87.9|69||76.3|69||93|93|>=80|80|76.9|87.2|67||75.7
South Carolina|75||77.6||80.1|80.3|82.6|83.6|81|81.1|82.2||83.3||83.8||77||92|---|---|78.10000000000001|81.2|86.9|80.2||75.5|77||94|---|---|79.80000000000001|80.10000000000001|86.9|78||76.4
South Dakota |83||82.7||82.7|83.9|83.9|83.7|84.1|84.1|84.2||82.89999999999999||82.1||45||90|92|>=50|84|67|89.8|64||69|46||86|89|>=50|76|69|89.5|75||60
Tennessee |87||86.3||87.2|87.9|88.5|89.8|90|90.5|90.4||89.3||90.4||88||95|95|89|83.1|83.3|92.60000000000001|71.3||82.1|89||96|97|92|85.7|82.1|93.5|68||83.6
Texas |88||88||88.3|89|89.1|89.7|90|90|---||90||89.7||87||96.5|96.7|88|86.3|88.1|93.8|80||86.7|88||96.6|96.8|89|85.6|88|93.8|80.10000000000001||86.4
Utah |80||83||83.9|84.8|85.2|86|87|87.4|88.2||88.1||88.2||78||88|92|84|77|80.60000000000001|90.4|75||77.8|78||86|91|80|79|81|90.60000000000001|76.3||77.5
Vermont|88||86.6||87.8|87.7|87.7|89.1|85.1|84.5|83.1||83.2||82.8||>=80||78|‡|‡|69|75|83.89999999999999|63||74|74||78|‡|‡|73|83|83.39999999999999|63||75
Virginia |83||84.5||85.3|85.7|86.7|86.9|87.5|87.5|88.8||89.8||89.1||88||96.39999999999999|96.39999999999999|>=95|86.3|80.5|93|70.39999999999999||83.3|86||96.39999999999999|96.5|91|86.1|77.9|92.80000000000001|69.19999999999999||82.39999999999999
Washington |77||76.4||78.2|78.2|79.7|79.4|86.7|81.1|83||---||83.6||---||---|---|---|---|---|---|---||---|68||90.7|92.5|79|82.1|79|84.7|70.5||76.5
West Virginia |79||81.4||84.5|86.5|89.8|89.4|90.2|91.3|92.1||91.10000000000001||91.2||>=80||>=95|>=95|>=50|87|89|91.3|91||85.39999999999999|>=80||>=95|>=95|>=50|87|86|91.5|81||85.3
Wisconsin |88||88||88.6|88.4|88.2|88.6|89.7|90.1|90.4||89.60000000000001||90.3||78||92|92|81|66.60000000000001|82.8|93.89999999999999|76||78.4|80||92|92|88|70.89999999999999|82.39999999999999|94.19999999999999|76||81.39999999999999
Wyoming|79||77||78.6|79.3|80|86.2|81.7|82.1|82.3||82.5||81.8||53||90|93|>=50|80|78|84.5|64||70.1|49||>=95|‡|‡|80|76|84.1|63||68
Bureau of Indian~   Education|---||---||---|---|---|---|---|---|65||‡||75||‡||‡|‡|‡|‡|‡|‡|‡||‡|75||---|---|---|---|---|---|79||75
Other jurisdictions
  Puerto Rico|---||---||---|---|---|---|73.9|77|78.10000000000001||75.7||73.8||---||---|---|---|---|75.7|74|75|\13\|74.9|---||---|---|---|---|73.8|63|75|\13\|73
---Not available.
‡Reporting standards not met.
\1\The time when students are identified as having certain characteristics varies by state or jurisdiction. Depending on the state or jurisdiction, a student may be included in a category if the relevant characteristic is reported in 9th-grade data, if the characteristic is reported in 12th-grade data, or if it is reported at any point during the student’s high school years.
\2\Students identified as children with disabilities under the Individuals with Disabilities Education Act (IDEA).
\3\Students who met the definition of English learner as outlined in the EDFacts workbook. For more information, see https://www2.ed.gov/about/inits/ed/edfacts/eden-workbook.html.
\4\Students who met the state or jurisdiction criteria for classification as economically disadvantaged. 
\5\States either report data for a combined "Asian/Pacific Islander" group or report the "Asian" and "Pacific Islander" groups separately. Total represents either a single value reported by the state for "Asian/Pacific Islander" or an aggregation of separate values reported for "Asian" and "Pacific Islander." "Asian/Pacific Islander" includes the "Filipino" group, which only California and Hawaii report separately.
\6\Includes imputed data for Idaho, Kentucky, and Oklahoma. Data were not available for these states because they had not yet started reporting ACGR data in 2011-12.
\7\Includes imputed data for Idaho. Data were not available for Idaho because this state had not yet started reporting ACGR data in 2012-13.
\8\Includes imputed data for Illinois and Texas.
\9\Includes imputed data for Illinois and Washington.
\10\Includes imputed data for New Mexico and Oklahoma.
\11\Estimated assuming a count of zero American Indian/Alaska Native students for Hawaii.
\12\Use data with caution. The Alabama State Department of Education has indicated that their ACGR data for 2010-11 through 2013-14 was misstated. For more information, please see https://www.oversight.gov/report/ed/calculating-and-reporting-graduation-rates-alabama. 
\13\Data for Puerto Rico are for students with "limited Spanish proficiency" or Spanish learners, instead of "English Learners," as Spanish is the language of instruction in Puerto Rico.
NOTE: The adjusted cohort graduation rate (ACGR) is the percentage of public high school freshmen who graduate with a regular diploma or a state-defined alternate high school diploma for students with the most significant cognitive disabilities within 4 years of starting 9th grade. Students who are entering 9th grade for the first time form a cohort for the graduating class. This cohort is "adjusted" by adding any students who subsequently transfer into the cohort and subtracting any students who subsequently transfer out, emigrate to another country, or die. Before 2017-18, the definition of ACGR included regular high school diplomas only. Values preceded by the ">=" symbol have been "blurred" (rounded) to protect student privacy. Race categories exclude persons of Hispanic ethnicity. In 2019-20, some states may have changed their requirements for a regular high school diploma to account for the impact of the coronavirus pandemic. These changes are at the discretion of each state but may have resulted in less comparability in the ACGRs between 2019-20 and other school years.
SOURCE: U.S. Department of Education, National Center for Education Statistics, EDFacts file 150, Data Group 695, and EDFacts file 151, Data Group 696, 2011-12 through 2021-22. (This table was prepared January 2024.)
"""


def _cell(text):
    try:
        return float(text) if "." in text else int(text)
    except ValueError:
        return text.replace("~", "\n") or None


def workbook(text=TABLE):
    book = Workbook()
    for line in text.strip("\n").split("\n"):
        book.active.append([_cell(cell) for cell in line.split("|")])
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
