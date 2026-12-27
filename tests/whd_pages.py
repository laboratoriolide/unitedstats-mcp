"""The Division's pages of minimum wages as read on 2026-12-25, cut to what matters.

The words and figures are its own. Gone are most attributes, the paragraphs on overtime,
and all but five years of the history.
"""

from unitedstats.whd import constants as c

STATES = """\
<p>Updated November 5, 2026</p>
<div id="states">
<div id="al"><h2>Alabama</h2><p>No state minimum wage law.</p><p><strong>Employers subject to the Fair Labor Standards Act must pay the current Federal minimum wage of $7.25 per hour.</strong></p></div>
<div id="ak"><h2>Alaska</h2><p><strong>Basic Minimum Rate (per hour): $14.00</strong></p></div>
<div id="as"><h2>American Samoa</h2><p>American Samoa has special minimum wage rates.</p></div>
<div id="az"><h2>Arizona</h2><p><strong>Basic Minimum Rate (per hour): $15.15</strong></p></div>
<div id="ar"><h2>Arkansas</h2><p class="applicable">Applicable to employers with 4 or more employees</p><p><strong>Basic Minimum Rate (per hour): $11.00</strong></p></div>
<div id="ca"><h2>California</h2><p class="applicable"><strong>Basic Minimum Rate (per hour): $16.90</strong></p><p>The minimum wage will be adjusted annually based upon a set formula.</p></div>
<div id="co"><h2>Colorado</h2><p><strong>Basic Minimum Rate (per hour): $15.16</strong></p><p>Minimum wage rate and overtime provisions applicable to retail and service, commercial support service, food and beverage, and health and medical industries.</p></div>
<div id="ct"><h2>Connecticut</h2><p><strong>Basic Minimum Rate (per hour): $16.94</strong></p><p>In restaurants and hotel restaurants, for the 7th consecutive day of work, premium pay is required at time and one half the minimum rate.</p></div>
<div id="de"><h2>Delaware</h2><p><strong>Basic Minimum Rate (per hour): $15.00</strong></p><p>The State adopts the federal minimum wage rate by reference if the federal rate is greater than the State rate.</p></div>
<div id="wdc"><h2>District of Columbia</h2><p><strong>Basic Minimum Rate (per hour): $18.40</strong></p><p>The minimum wage is adjusted annually on July 1 based on a set formula.</p></div>
<div id="fl"><h2>Florida</h2><p><strong>Basic Minimum Rate (per hour): $15.00</strong></p><p>The Florida minimum wage is scheduled to be updated annually based on a set formula beginning January 1, 2028.</p></div>
<div id="ga"><h2>Georgia</h2><p class="applicable">Applicable to employers of 6 or more employees</p><p><strong>Basic Minimum Rate (per hour): $5.15</strong></p><p>The State law excludes from coverage any employment that is subject to the federal Fair Labor Standards Act when the federal rate is greater than the State rate.</p><p><strong>Employers subject to the Fair Labor Standards Act must pay the current Federal minimum wage of $7.25 per hour.</strong></p></div>
<div id="gu"><h2>Guam</h2><p><strong>Basic Minimum Rate (per hour): $9.25</strong></p></div>
<div id="hi"><h2>Hawaii</h2><p><strong>Basic Minimum Rate (per hour): $16.00</strong></p><p>An employee earning a guaranteed monthly compensation of $4,000 or more is exempt from the State minimum wage and overtime law.</p><p>Domestic service workers are subject to Hawaii's minimum wage and overtime requirements. Act 248, Regular Session 2013.</p><p>The State law excludes from coverage any employment that is subject to the federal Fair Labor Standards Act unless the State wage rate is higher than the federal rate.</p></div>
<div id="id"><h2>Idaho</h2><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p></div>
<div id="il"><h2>Illinois</h2><p class="applicable">Applicable to employers of 4 or more employees, excluding family members</p><p><strong>Basic Minimum Rate (per hour): $15.00</strong></p></div>
<div id="in"><h2>Indiana</h2><p class="applicable">Applicable to employers of 2 or more employees</p><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p></div>
<div id="ia"><h2>Iowa</h2><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p><p>The Iowa minimum wage equals the federal minimum wage rate if it is set below the federal rate.</p></div>
<div id="ks"><h2>Kansas</h2><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p><p>The State law excludes from coverage any employment that is subject to the federal Fair Labor Standards Act.</p></div>
<div id="ky"><h2>Kentucky</h2><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p><p>The 7th day overtime law, which is separate from the minimum wage law, requires employers who permit covered employees to work seven days in any one workweek to pay the employee at a rate of time and one-half for hours worked on the seventh day when employees work all seven days of the workweek. The 7th day overtime law does not apply when the employee is not permitted to work over 40 hours total in the workweek.</p><p>The state adopts the federal minimum wage rate by reference if the federal rate is greater than the State rate.</p></div>
<div id="la"><h2>Louisiana</h2><p>No state minimum wage law.</p><p><strong>Employers subject to the Fair Labor Standards Act must pay the current Federal minimum wage of $7.25 per hour.</strong></p></div>
<div id="me"><h2>Maine</h2><p><strong>Basic Minimum Rate (per hour): $15.10</strong></p><p>If the highest federal minimum wage is increased in excess of the State minimum wage in effect, then the State minimum wage will increase to the same amount, effective on the same date as the increase in the federal minimum wage.</p><p>The minimum wage is adjusted annually based on a set formula.</p></div>
<div id="md"><h2>Maryland</h2><p><strong>Basic Minimum Rate (per hour): $15.00</strong></p></div>
<div id="ma"><h2>Massachusetts</h2><p><strong>Basic Minimum Rate (per hour): $15.00</strong></p><p>In no case shall the Massachusetts minimum wage rate be less than $0.50 higher than the effective federal minimum rate.</p></div>
<div id="mi"><h2>Michigan</h2><p class="applicable">Applicable to employers of 2 or more employees</p><p><strong>Basic Minimum Rate (per hour): $13.73</strong></p><p>The Michigan minimum wage is scheduled to increase on January 1, 2027 to $15.00 per hour and then will be adjusted annually based on a set formula.</p><p>The State law excludes from coverage any employment that is subject to the federal Fair Labor Standards Act unless the State wage rate is higher than the federal rate.&nbsp;</p></div>
<div id="mn"><h2>Minnesota</h2><p><strong>Basic Minimum Rate (per hour): $11.41</strong></p><p>The minimum wage is adjusted annually based on a set formula.</p></div>
<div id="ms"><h2>Mississippi</h2><p>No state minimum wage law.</p><p><strong>Employers subject to the Fair Labor Standards Act must pay the current Federal minimum wage of $7.25 per hour.</strong></p></div>
<div id="mo"><h2>Missouri</h2><p><strong>Basic Minimum Rate (per hour): $15.00</strong></p><p>In addition to the exemption for federally covered employment, the law exempts, among others, employees of a retail or service business with gross annual sales or business done of less than $500,000.</p></div>
<div id="mt"><h2>Montana</h2><p class="applicable">Businesses with gross annual sales of more than $110,000</p><p><strong>Basic Minimum Rate (per hour): $10.85</strong></p><p class="applicable">Businesses not covered by the Fair Labor Standards Act with gross annual sales of $110,000 or less</p><p><strong>Basic Minimum Rate (per hour): $4.00</strong></p><p>A business not covered by the federal Fair Labor Standards Act whose gross annual sales are $110,000 or less may pay $4.00 per hour. However, if an individual employee is producing or moving goods between states or otherwise covered by the federal Fair Labor Standards Act, that employee must be paid the greater of either the federal minimum wage or Montana's minimum wage.</p><p>The minimum wage is adjusted annually based on a set formula.</p></div>
<div id="ne"><h2>Nebraska</h2><p class="applicable">Applicable to employers of 4 or more employees</p><p><strong>Basic Minimum Rate (per hour): $15.00</strong></p></div>
<div id="nv"><h2>Nevada</h2><p><strong>Basic Minimum Rate (per hour): $12.00</strong></p></div>
<div id="nh"><h2>New Hampshire</h2><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p><p>The New Hampshire minimum wage equals the federal minimum wage when set below the federal rate.</p></div>
<div id="nj"><h2>New Jersey</h2><p><strong>Basic Minimum Rate (per hour): $15.92</strong></p><p>The minimum wage is adjusted annually based on a set formula.</p><p>There is a minimum wage of $15.23 per hour for employers who employ fewer than 6 people and employees engaged in seasonal employment.</p></div>
<div id="nm"><h2>New Mexico</h2><p><strong>Basic Minimum Rate (per hour): $12.00</strong></p></div>
<div id="ny"><h2>New York</h2><p><strong>Basic Minimum Rate (per hour): $17.00 (New York City, Nassau County, Suffolk County, &amp; Westchester County); $16.00 (remainder of the state)</strong></p><p>The New York minimum wage equals the federal minimum wage when set below the federal rate.</p><p>Employees receive 1 hour of pay at minimum wage rate in addition to owed wages when spread of hours exceeds 10 hours, there is a split shift, or both.</p></div>
<div id="nc"><h2>North Carolina</h2><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p></div>
<div id="nd"><h2>North Dakota</h2><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p></div>
<div id="cnmi"><h2>Northern Mariana Islands</h2><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p></div>
<div id="oh"><h2>Ohio</h2><p class="applicable">Employers with annual gross receipts of $405,000 or more</p><p><strong>Basic Minimum Rate (per hour): $11.00</strong></p><p class="applicable">Employers with annual gross receipts under $405,000</p><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p><p>The minimum wage is adjusted annually based on a set formula</p></div>
<div id="ok"><h2>Oklahoma</h2><p class="applicable">Employers with ten or more full time employees at any one location or employers with annual gross sales over $100,000 irrespective of number of full time employees.</p><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p><p class="applicable">All other employers</p><p><strong>Basic Minimum Rate (per hour): $2.00</strong></p><p>The Oklahoma state minimum wage law does not contain current dollar minimums. Instead the state adopts the federal minimum wage rate by reference.</p><p>The State law excludes from coverage any employment that is subject to the federal Fair Labor Standards Act.</p></div>
<div id="or"><h2>Oregon</h2><p><strong>Basic Minimum Rate (per hour): $15.55 (standard state rate); $16.80 (Portland Metro Area); $14.55 (Non-Urban counties)</strong></p><p>The Oregon minimum wage is adjusted annually on July 1 based on a set formula. There is a higher minimum wage in the Portland metro area and a lower minimum wage in non-urban counties. See Minimum wage increase schedule.</p></div>
<div id="pa"><h2>Pennsylvania</h2><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p></div>
<div id="pr"><h2>Puerto Rico</h2><p class="applicable">Applicable to all employees covered by the federal Fair Labor Standards Act (FLSA) except for agricultural employees and employees of municipalities and the Commonwealth of Puerto Rico.</p><p><strong>Basic Minimum Rate (per hour): $10.50</strong></p><p>Employers covered by the FLSA but who are not subject to the Puerto Rico Minimum Wage Act must pay at least the federal minimum wage of $7.25 per hour.</p></div>
<div id="ri"><h2>Rhode Island</h2><p><strong>Basic Minimum Rate (per hour): $16.00</strong></p><p>Time and one-half premium pay for work on Sundays and holidays in retail and certain other businesses is required under two laws that are separate from the minimum wage law.</p></div>
<div id="sc"><h2>South Carolina</h2><p>No state minimum wage law.</p><p><strong>Employers subject to the Fair Labor Standards Act must pay the current federal minimum wage of $7.25 per hour.</strong></p></div>
<div id="sd"><h2>South Dakota</h2><p><strong>Basic Minimum Rate (per hour): $11.85</strong></p><p>The minimum wage is adjusted annually based on a set formula.</p></div>
<div id="tn"><h2>Tennessee</h2><p>No state minimum wage law.</p><p><strong>Employers subject to the Fair Labor Standards Act must pay the current Federal minimum wage of $7.25 per hour.</strong></p></div>
<div id="tx"><h2>Texas</h2><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p><p>The State law excludes from coverage any employment that is subject to the federal Fair Labor Standards Act.</p><p>The Texas State minimum wage law does not contain current dollar minimums. Instead the State adopts the federal minimum wage rate by reference.</p></div>
<div id="ut"><h2>Utah</h2><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p><p>The State law excludes from coverage any employment that is subject to the federal Fair Labor Standards Act.</p></div>
<div id="vt"><h2>Vermont</h2><p class="applicable">Applicable to employers of two or more employees</p><p><strong>Basic Minimum Rate (per hour): $14.42</strong></p><p>The Vermont minimum wage is adjusted annually based on a set formula. The State minimum wage is automatically replaced with the federal minimum wage rate if it is higher than the State minimum.</p></div>
<div id="vi"><h2>Virgin Islands</h2><p><strong>Basic Minimum Rate (per hour): $10.50</strong></p></div>
<div id="va"><h2>Virginia</h2><p class="applicable"><strong>Basic Minimum Rate (per hour): $12.77</strong></p><p>The Virginia minimum wage is adjusted annually based on a set formula.</p></div>
<div id="wa"><h2>Washington</h2><p><strong>Basic Minimum Rate (per hour): $17.13</strong></p><p>The minimum wage is adjusted annually based on a set formula.</p></div>
<div id="wv"><h2>West Virginia</h2><p class="applicable">Applicable to employers of 6 or more employees at one location</p><p><strong>Basic Minimum Rate (per hour): $8.75</strong></p></div>
<div id="wi"><h2>Wisconsin</h2><p><strong>Basic Minimum Rate (per hour): $7.25</strong></p></div>
<div id="wy"><h2>Wyoming</h2><p><strong>Basic Minimum Rate (per hour): $5.15</strong></p><p>Employers subject to the Fair Labor Standards Act must pay the current Federal minimum wage of $7.25 per hour.</p></div>
</div>
"""
BOTH = """\
<table><caption><strong>Consolidated State Minimum Wage Update Table</strong><sup>1</sup><br><strong>(Effective Date: September 30, 2026)</strong></caption>
<tr><th>Greater than federal MW</th><th>Equals federal MW of $7.25</th><th>No state MW or state MW is lower than $7.25.<br>Employers covered by the FLSA must pay the federal MW of $7.25.</th></tr>
<tr><td>AK $14.00</td><td>CNMI</td><td>AL</td></tr>
<tr><td>AR $11.00</td><td>IA</td><td>GA</td></tr>
<tr><td>AZ $15.15</td><td>ID</td><td>LA</td></tr>
<tr><td>CA $16.90</td><td>IN</td><td>MS</td></tr>
<tr><td>CO $15.16</td><td>KS</td><td>SC</td></tr>
<tr><td>CT $16.94</td><td>KY</td><td>TN</td></tr>
<tr><td>DC $18.40</td><td>NC</td><td>WY</td></tr>
<tr><td>DE $15.00</td><td>ND</td><td>AS<sup>2</sup></td></tr>
<tr><td>FL $15.00</td><td>NH</td><td>&nbsp;</td></tr>
<tr><td>HI $16.00</td><td>OK</td><td>&nbsp;</td></tr>
<tr><td>IL $15.00</td><td>PA</td><td>&nbsp;</td></tr>
<tr><td>MA $15.00</td><td>TX</td><td>&nbsp;</td></tr>
<tr><td>MD $15.00</td><td>UT</td><td>&nbsp;</td></tr>
<tr><td>ME $15.10</td><td>WI</td><td>&nbsp;</td></tr>
<tr><td>MI $13.73</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>MN $11.41</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>MO $15.00</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>MT $10.85<sup>3</sup></td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>NE $15.00</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>NJ $15.92 or $15.23<sup>4</sup></td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>NM $12.00</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>NV $12.00</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>NY $17.00 or $16.00<sup>5</sup></td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>OH $11.00 or $7.25<sup>6</sup></td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>OR $16.80 or $15.55 or $14.55<sup>7</sup></td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>PR $10.50</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>RI $16.00</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>SD $11.85</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>VA $12.77</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>VT $14.42</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>WA $17.13</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>WV $8.75</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>VI $10.50</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>GU $9.25</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td><strong>30 States + DC, GU, PR&nbsp;&amp; VI</strong></td><td><strong>13 States + CNMI</strong></td><td><strong>7 States + AS</strong></td></tr>
</table>
<p>This document was last revised on November 5, 2026.</p>
"""
TIPPED = """\
<p><strong>November 5, 2026</strong></p>
<table><caption><strong>Table of Minimum Hourly Wages for Tipped Employees, by State</strong></caption>
<tr><th>Jurisdiction</th><th>Basic Combined Cash &amp; Tip Minimum Wage Rate</th><th>Maximum Tip Credit Against Minimum Wage</th><th>Minimum Cash Wage <sup>1</sup></th><th>Definition of Tipped Employee by Minimum Tips received (monthly unless otherwise specified)</th></tr>
<tr><td><strong>FEDERAL: </strong>Fair Labor Standards Act (FLSA)</td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td colspan="5"><strong>State requires employers to pay tipped employees full state minimum wage before tips</strong></td></tr>
<tr><td><strong>Alaska</strong></td><td>&nbsp;</td><td>&nbsp;</td><td>$14.00</td><td>&nbsp;</td></tr>
<tr><td><strong>California</strong></td><td>&nbsp;</td><td>&nbsp;</td><td>$16.90</td><td>&nbsp;</td></tr>
<tr><td><strong>Guam</strong></td><td>&nbsp;</td><td>&nbsp;</td><td>$9.25</td><td>&nbsp;</td></tr>
<tr><td><strong>Minnesota</strong></td><td>&nbsp;</td><td>&nbsp;</td><td>$11.41</td><td>&nbsp;</td></tr>
<tr><td><strong>Montana:</strong></td><td>&nbsp;</td><td>&nbsp;</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>Business with gross annual sales over $110,000</td><td>&nbsp;</td><td>&nbsp;</td><td>$10.85</td><td>&nbsp;</td></tr>
<tr><td>Business not covered by the Fair Labor Standards Act with gross annual sales of $110,000 or less</td><td>&nbsp;</td><td>&nbsp;</td><td>$4.00</td><td>&nbsp;</td></tr>
<tr><td><p><strong>Nevada</strong>&nbsp;</p><p>&nbsp;</p></td><td>&nbsp;</td><td>&nbsp;</td><td>$12.00</td><td>&nbsp;</td></tr>
<tr><td><p><strong>Oregon</strong></p><p>The Oregon minimum wage varies by region.</p></td><td>&nbsp;</td><td>&nbsp;</td><td>$15.55 (standard statewide); $16.80 (Portland metro); $14.55 (nonurban counties)</td><td>&nbsp;</td></tr>
<tr><td><strong>Washington</strong></td><td>&nbsp;</td><td>&nbsp;</td><td>$17.13</td><td>&nbsp;</td></tr>
<tr><td colspan="5"><strong>State requires employers to pay tipped employees a minimum cash wage above the minimum cash wage required under the federal Fair Labor Standards Act ($2.13/hour)</strong></td></tr>
<tr><td><strong>Arizona</strong></td><td>$15.15</td><td>$3.00</td><td>$12.15</td><td>Not specified</td></tr>
<tr><td><strong>Arkansas</strong></td><td>$11.00</td><td>$8.37</td><td>$2.63</td><td>Not specified</td></tr>
<tr><td><strong>Colorado</strong></td><td>$15.16</td><td>$3.02</td><td>$12.14</td><td>More than $30</td></tr>
<tr><td><strong>Connecticut </strong><sup>2</sup></td><td>$16.94</td><td>&nbsp;</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>Hotel, restaurant</td><td>&nbsp;</td><td>$10.56</td><td>$6.38</td><td>Not specified</td></tr>
<tr><td>Bartenders who customarily receive tips</td><td>&nbsp;</td><td>$8.71</td><td>$8.23</td><td>&nbsp;</td></tr>
<tr><td><strong>Delaware</strong></td><td>$15.00</td><td>$12.77</td><td>$2.23</td><td>More than $30</td></tr>
<tr><td><strong>District of Columbia</strong><sup>3</sup></td><td>$18.40</td><td>$8.10</td><td>$10.30</td><td>Not specified</td></tr>
<tr><td><strong>Florida</strong><sup>4</sup></td><td>$15.00</td><td>$3.02</td><td>$11.98</td><td>More than $30</td></tr>
<tr><td><strong>Hawaii*</strong></td><td>$16.00</td><td>$1.25</td><td>$14.75</td><td>&nbsp;</td></tr>
<tr><td colspan="5">*Hawaii: Tip Credit in Hawaii is permissible if the combined amount the employee receives from the employer and in tips is at least $7.00 more than the applicable minimum wage.</td></tr>
<tr><td><strong>Idaho</strong></td><td>$7.25</td><td>$3.90</td><td>$3.35</td><td>More than $30</td></tr>
<tr><td><strong>Illinois</strong></td><td>$15.00</td><td>40% of the applicable minimum wage ($6.00)</td><td>$9.00</td><td>Not specified</td></tr>
<tr><td><strong>Iowa</strong></td><td>$7.25</td><td>40% of the applicable minimum wage ($2.90)</td><td>$4.35</td><td>More than $30</td></tr>
<tr><td><strong>Maine</strong></td><td>$15.10</td><td>50% of the applicable minimum wage ($7.55)</td><td>$7.55</td><td>More than $191</td></tr>
<tr><td><strong>Maryland</strong></td><td>$15.00</td><td>$11.37</td><td>$3.63</td><td>More than $30</td></tr>
<tr><td><strong>Massachusetts</strong></td><td>$15.00</td><td>$8.25</td><td>$6.75</td><td>More than $20</td></tr>
<tr><td><strong>Michigan</strong><sup>15</sup></td><td>$13.73</td><td>$8.24</td><td>$5.49</td><td>Not specified</td></tr>
<tr><td><strong>Missouri</strong></td><td>$15.00</td><td>50% of the applicable minimum wage ($7.50)</td><td>$7.50</td><td>Not specified</td></tr>
<tr><td><strong>New Hampshire</strong></td><td>$7.25</td><td>$3.98</td><td>$3.27</td><td>More than $30</td></tr>
<tr><td><strong>New Jersey </strong><sup>6</sup></td><td>$15.92</td><td>$9.87</td><td>$6.05</td><td>More than $30</td></tr>
<tr><td><strong>New Mexico</strong></td><td>&nbsp; $12.00</td><td>&nbsp; $9.00</td><td>$3.00</td><td>More than $30</td></tr>
<tr><td><strong>New York</strong></td><td>$17.00 (NYC, Long Island, &amp; Westchester); $16.00 (remainder of NY state)</td><td>Tipped workers' minimum wage rates vary by region and type of employer. See New York's Minimum Wage: Overview.</td><td>&nbsp;</td><td>Not specified</td></tr>
<tr><td><strong>North Dakota</strong></td><td>$7.25</td><td>33% of the applicable minimum wage ($2.39)</td><td>$4.86</td><td>More than $30</td></tr>
<tr><td><strong>Ohio </strong><sup>7</sup><strong>&nbsp;</strong><br><br>Employers with annual gross receipts of $405,000 or more</td><td>$11.00</td><td>$5.50</td><td>$5.50</td><td>More than $30</td></tr>
<tr><td><strong>Oklahoma </strong><sup>8</sup></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>Not specified</td></tr>
<tr><td><strong>Pennsylvania</strong></td><td>$7.25</td><td>$4.42</td><td>$2.83</td><td>$135 per month</td></tr>
<tr><td><strong>Rhode Island</strong></td><td>$16.00</td><td>$12.11</td><td>$3.89</td><td>More than $30</td></tr>
<tr><td><strong>South Dakota</strong></td><td>$11.85</td><td>50% of the applicable minimum wage ($5.92)</td><td>$5.93</td><td>More than $35</td></tr>
<tr><td><strong>Vermont&nbsp;</strong></td><td>$14.42</td><td>50% of the applicable minimum wage ($7.21)</td><td>$7.21</td><td>More than $120<br>&nbsp;</td></tr>
<tr><td><strong>Virgin Islands</strong></td><td>$10.50</td><td>$6.30</td><td>40% of the applicable minimum wage ($4.20)</td><td>Not specified</td></tr>
<tr><td><strong>Wisconsin </strong><sup>9</sup></td><td>$7.25</td><td>$4.92</td><td>$2.33</td><td>Not specified</td></tr>
<tr><td><strong>West Virginia </strong><sup>10</sup></td><td>$8.75</td><td>70% of the applicable minimum wage ($6.13)</td><td>$2.62</td><td>Not specified</td></tr>
<tr><td colspan="5"><strong>State minimum cash wage payment is the same as that required under the federal Fair Labor Standards Act ($2.13/hr.)&nbsp;</strong></td></tr>
<tr><td><strong>Alabama </strong><sup>11</sup></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>American Samoa</strong></td><td>Special minimum wage rates</td><td>&nbsp;</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>Georgia </strong><sup>11</sup></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>Indiana</strong></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>Kansas </strong><sup>12</sup></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>Not specified</td></tr>
<tr><td><strong>Kentucky</strong></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>Louisiana </strong><sup>11</sup><strong>&nbsp;</strong></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>Mississippi </strong><sup>11</sup></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>Nebraska</strong></td><td>$15.00</td><td>$12.87</td><td>$2.13</td><td>Not specified</td></tr>
<tr><td><strong>North Carolina </strong><sup>13</sup></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $20</td></tr>
<tr><td><strong>Commonwealth of the Northern Mariana Islands</strong></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>Puerto Rico&nbsp;</strong></td><td>$10.50</td><td>$8.37</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>South Carolina </strong><sup>11</sup></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>Tennessee </strong><sup>11</sup></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>Texas </strong><sup>12</sup></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $20</td></tr>
<tr><td><strong>Utah </strong><sup>12</sup></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>Virginia</strong></td><td>$12.77</td><td>$10.64</td><td>$2.13</td><td>More than $30</td></tr>
<tr><td><strong>Wyoming </strong><sup>14</sup></td><td>$7.25</td><td>$5.12</td><td>$2.13</td><td>More than $30</td></tr>
</table>
<p><strong><sup>1</sup></strong> Other additional deductions are permitted, for example for meals and lodging.</p>
<p><strong><sup>2</sup></strong><strong> Connecticut.</strong> The Connecticut minimum wage is adjusted annually based on a set formula.</p>
<p><strong><sup>3</sup></strong> <strong>District of Columbia.</strong> Employers must currently pay a minimum cash wage of at least 56% the standard minimum wage and may claim the remaining difference in tip credit.</p>
<p><strong><sup>4</sup></strong> <strong>Florida.</strong> The Florida minimum wage is scheduled to be updated annually based on a set formula beginning January 1, 2028.</p>
<p><strong><sup>6</sup></strong> <strong>New Jersey.</strong> An employer is eligible to apply a tip credit against the full state minimum hourly wage only if the tipped employees have been informed in advance of the amount of the cash wage that is to be paid; the amount of the tip credit claimed by the employer; that all tips received must be retained by the employee, except in case of a valid tip pool arrangement limited to tipped employees; and of the requirements of the relevant New Jersey regulations. There is a minimum wage of $15.23 per hour for employers who employ fewer than 6 people and employees engaged in seasonal employment.</p>
<p><strong><sup>7</sup></strong> <strong>Ohio.</strong> For employees of employers with gross annual sales of less than $405,000, the state minimum wage is $7.25 per hour.</p>
<p><strong><sup>8</sup></strong> <strong>Oklahoma.</strong> For employers with fewer than 10 full-time employees at any one location who have gross annual sales of $100,000 or less, the basic minimum rate is $2.00 per hour. Employers with ten or more full time employees at any one location or annual gross sales over $100,000 that are not covered by the FLSA can take a tip credit of no more than 50 percent ($3.62) of the applicable minimum wage of $7.25. &nbsp;The State law excludes from coverage any employment that is subject to the federal Fair Labor Standards Act.</p>
<p><strong><sup>9</sup></strong> <strong>Wisconsin.</strong> A cash wage of $2.13 per hour may be paid to an opportunity employee -– an employee who is not yet 20 years old and who has been in employment status with a particular employer for 90 or fewer consecutive calendar days from the date of initial employment -- who is a tipped employee. (The minimum wage for opportunity employees is $5.90 per hour.)</p>
<p><strong><sup>10</sup></strong> <strong>West Virginia.</strong> The state minimum wage law applies only to employers with six or more employees and to state agencies.</p>
<p><strong><sup>11</sup></strong> The following states do not have state minimum wage laws: <strong>Alabama</strong>, <strong>Louisiana</strong>, <strong>Mississippi</strong>, <strong>South Carolina</strong>, and <strong>Tennessee</strong>. <strong>Georgia</strong> has a state minimum wage law, but it does not apply to tipped employees. Employers in these states must pay employees covered by the Federal Fair Labor Standards Act at least the federal minimum wage.</p>
<p><strong><sup>12</sup></strong> The minimum wage laws in <strong>Kansas</strong>, <strong>Oklahoma</strong>, <strong>Texas</strong>, and <strong>Utah</strong> exclude from coverage any employment that is subject to the federal Fair Labor Standards Act.</p>
<p><strong><sup>13</sup></strong> <strong>North Carolina.</strong> Tip credit is not permitted unless the employer obtains from each employee, either monthly or each pay period, a signed certification of the amount of tips received. Employers must notify employees in advance of the amount of cash wages they will be paid and the amount that wages will be increased using the tip credit.</p>
<p><strong><sup>14 </sup></strong><strong>Wyoming.</strong> The Wyoming minimum wage is $5.15 per hour. Employers must pay employees covered by the federal Fair Labor Standards Act at least the federal minimum wage.</p>
<p><strong><sup>15 </sup></strong><strong>Michigan.</strong> The minimum direct cash wage for tipped employees in Michigan is scheduled to increase annually until it reaches 50 percent of the state minimum wage in 2031. Additionally, the Michigan minimum wage is scheduled to increase on January 1, 2027 (to $15.00 per hour); it is then scheduled to be adjusted annually based on a set formula.</p>
"""
HISTORY = """\
<table><caption>Minimum Wage changes by state for 1968 to 1981.</caption>
<tr><th>State or other<br>jurisdiction</th><th>1968 (a)</th><th>1979</th><th>1981</th></tr>
<tr><td>Federal (FLSA)</td><td>$1.15 &amp; $1.60</td><td>$2.90</td><td>$3.35</td></tr>
<tr><td>Alabama</td><td>...</td><td>...</td><td>...</td></tr>
<tr><td>Alaska</td><td>2.10</td><td>3.40</td><td>3.85</td></tr>
<tr><td>Arizona</td><td>18.72 - 26.40/wk(b)</td><td>...</td><td>...</td></tr>
<tr><td>Arkansas</td><td>1.25/day(b)</td><td>2.30</td><td>2.70</td></tr>
<tr><td>California</td><td>1.65(b)</td><td>2.90</td><td>3.35</td></tr>
<tr><td>Colorado</td><td>1.00 - 1.25(b)</td><td>1.90</td><td>1.90</td></tr>
<tr><td>Connecticut</td><td>1.40</td><td>2.91</td><td>3.37</td></tr>
<tr><td>Delaware</td><td>1.25</td><td>2.00</td><td>2.00</td></tr>
<tr><td>Florida</td><td>...</td><td>...</td><td><strong>$12.00</strong></td></tr>
<tr><td>Georgia</td><td>...</td><td>1.23</td><td><strong>$5.15</strong></td></tr>
<tr><td>Hawaii</td><td>1.25</td><td>2.65</td><td>3.10</td></tr>
<tr><td>Idaho</td><td>1.15</td><td>2.30</td><td>2.30</td></tr>
<tr><td>Illinois</td><td>...</td><td>2.30</td><td>2.30</td></tr>
<tr><td>Indiana</td><td>1.15</td><td>2.00</td><td>2.00</td></tr>
<tr><td>Iowa</td><td>...</td><td>...</td><td>...</td></tr>
<tr><td>Kansas</td><td>...</td><td>1.60</td><td>1.60</td></tr>
<tr><td>Kentucky</td><td>.65 - .75(b)</td><td>2.00</td><td>2.15</td></tr>
<tr><td>Louisiana</td><td>...</td><td>...</td><td>...</td></tr>
<tr><td>Maine</td><td>1.40</td><td>2.90</td><td>3.35</td></tr>
<tr><td>Maryland</td><td>1.00 &amp; 1.15</td><td>2.90</td><td>3.35</td></tr>
<tr><td>Massachusetts</td><td>1.60</td><td>2.90</td><td>3.35</td></tr>
<tr><td>Michigan</td><td>1.25</td><td>2.90</td><td>3.35</td></tr>
<tr><td>Minnesota</td><td>.70 - 1.15(b)</td><td>2.30</td><td>3.10</td></tr>
<tr><td>Mississippi</td><td>...</td><td>...</td><td>...</td></tr>
<tr><td>Missouri</td><td>...</td><td>...</td><td>...</td></tr>
<tr><td>Montana</td><td>...</td><td>2.00</td><td>2.00</td></tr>
<tr><td>Nebraska</td><td>1.00</td><td>1.60</td><td>1.60</td></tr>
<tr><td>Nevada</td><td>1.25</td><td>2.75</td><td>2.75</td></tr>
<tr><td>New Hampshire</td><td>1.40</td><td>2.90</td><td>3.35</td></tr>
<tr><td>New Jersey</td><td>1.40</td><td>2.50</td><td>3.35</td></tr>
<tr><td>New Mexico</td><td>1.15 - 1.40</td><td>2.30</td><td>2.90</td></tr>
<tr><td>New York</td><td>1.60</td><td>2.90</td><td>3.35</td></tr>
<tr><td>North Carolina</td><td>1.00</td><td>2.50</td><td>2.90</td></tr>
<tr><td>North Dakota</td><td>1.00 - 1.25</td><td>2.10 - 2.30</td><td>2.80 - 3.10</td></tr>
<tr><td>Ohio</td><td>.75 - 1.25(b)</td><td>2.30</td><td>2.30</td></tr>
<tr><td>Oklahoma</td><td>1.00</td><td>2.00</td><td>3.10</td></tr>
<tr><td>Oregon</td><td>1.25</td><td>2.30</td><td>3.10</td></tr>
<tr><td>Pennsylvania</td><td>1.15</td><td>2.90</td><td>3.35</td></tr>
<tr><td>Rhode Island</td><td>1.40</td><td>2.30</td><td>2.90</td></tr>
<tr><td>South Carolina</td><td>...</td><td>...</td><td>...</td></tr>
<tr><td>South Dakota</td><td>17.00 - 20.00/wk</td><td>2.30</td><td>2.30</td></tr>
<tr><td>Tennessee</td><td>...</td><td>...</td><td>...</td></tr>
<tr><td>Texas</td><td>...</td><td>1.40</td><td>1.40</td></tr>
<tr><td>Utah</td><td>1.00 - 1.15(b)</td><td>2.20 - 2.45(b)</td><td>2.50 - 2.75(b)</td></tr>
<tr><td>Vermont</td><td>1.40</td><td>2.90</td><td>3.35</td></tr>
<tr><td>Virginia</td><td>...</td><td>2.35</td><td>2.65</td></tr>
<tr><td>Washington</td><td>1.60</td><td>2.30</td><td>2.30</td></tr>
<tr><td>West Virginia</td><td>1.00</td><td>2.20</td><td>2.75</td></tr>
<tr><td>Wisconsin</td><td>1.25 (b)</td><td>2.80</td><td>3.25</td></tr>
<tr><td>Wyoming</td><td>1.20</td><td>1.60</td><td>1.60</td></tr>
<tr><td>District of Columbia</td><td>1.25 - 1.40</td><td>2.46 - 3.00</td><td>2.50 - 3.75</td></tr>
<tr><td>Guam</td><td>1.25</td><td>2.90</td><td>3.35</td></tr>
<tr><td>Puerto Rico</td><td>.43 - 1.60</td><td>1.20 - 2.50</td><td>1.20 - 3.10</td></tr>
<tr><td>U.S. Virgin Islands</td><td>NA</td><td>2.90</td><td>3.35</td></tr>
</table>
<table><caption>Minimum changes by state for 2020 to 2024.</caption>
<tr><th>State or other<br>jurisdiction</th><th>2021</th><th>2024</th></tr>
<tr><td>Federal (FLSA)</td><td>7.25</td><td>7.25</td></tr>
<tr><td>Alabama</td><td>...</td><td>...</td></tr>
<tr><td>Alaska</td><td><strong>10.34</strong></td><td><strong>11.73</strong></td></tr>
<tr><td>Arizona</td><td><strong>12.15</strong></td><td><strong>14.35</strong></td></tr>
<tr><td>Arkansas</td><td><strong>11.00</strong></td><td>11.00</td></tr>
<tr><td>California</td><td><strong>13.00</strong></td><td><strong>16.00</strong></td></tr>
<tr><td>Colorado</td><td><strong>12.32</strong></td><td><strong>14.42</strong></td></tr>
<tr><td>Connecticut</td><td><strong>13.00</strong></td><td><strong>15.69</strong></td></tr>
<tr><td>Delaware</td><td>9.25</td><td><strong>13.25</strong></td></tr>
<tr><td>Florida</td><td><strong>10.00</strong></td><td>12.00</td></tr>
<tr><td>Georgia</td><td>5.15(d)</td><td>5.15(d)</td></tr>
<tr><td>Hawaii</td><td>10.10</td><td><strong>14.00</strong></td></tr>
<tr><td>Idaho</td><td>7.25</td><td>7.25</td></tr>
<tr><td>Illinois</td><td><strong>11.00[c]</strong></td><td><strong>14.00[c]</strong></td></tr>
<tr><td>Indiana</td><td>7.25(e)</td><td>7.25(e)</td></tr>
<tr><td>Iowa</td><td>7.25</td><td>7.25</td></tr>
<tr><td>Kansas</td><td>7.25</td><td>7.25</td></tr>
<tr><td>Kentucky</td><td>7.25</td><td>7.25</td></tr>
<tr><td>Louisiana</td><td>...</td><td>...</td></tr>
<tr><td>Maine</td><td><strong>12.15</strong></td><td><strong>14.15</strong></td></tr>
<tr><td>Maryland</td><td><strong>11.75</strong></td><td><strong>15.00</strong></td></tr>
<tr><td>Massachusetts</td><td><strong>13.50</strong></td><td>15.00</td></tr>
<tr><td>Michigan</td><td>9.65(e)</td><td><strong>10.33</strong>(e)</td></tr>
<tr><td>Minnesota</td><td><strong>10.08</strong>(g)</td><td><strong>10.85</strong>(g)</td></tr>
<tr><td>Mississippi</td><td>...</td><td>...</td></tr>
<tr><td>Missouri</td><td><strong>10.30</strong></td><td><strong>12.30</strong></td></tr>
<tr><td>Montana</td><td><strong>8.75</strong>(g)</td><td><strong>10.30</strong>(g)</td></tr>
<tr><td>Nebraska</td><td>9.00[c]</td><td><strong>12.00</strong>[c]</td></tr>
<tr><td>Nevada</td><td><strong>8.75-9.75</strong></td><td><strong>12.00</strong></td></tr>
<tr><td>New Hampshire</td><td>7.25</td><td>7.25</td></tr>
<tr><td>New Jersey</td><td><strong>12.00</strong></td><td><strong>15.13</strong></td></tr>
<tr><td>New Mexico</td><td><strong>10.50</strong></td><td>12.00</td></tr>
<tr><td>New York</td><td><strong>12.50</strong></td><td><strong>15.00</strong></td></tr>
<tr><td>North Carolina</td><td>7.25</td><td>7.25</td></tr>
<tr><td>North Dakota</td><td>7.25</td><td>7.25</td></tr>
<tr><td>Ohio</td><td><strong>8.80</strong></td><td><strong>10.45</strong></td></tr>
<tr><td>Oklahoma</td><td>2.00-7.25(g)</td><td>2.00-7.25(g)</td></tr>
<tr><td>Oregon</td><td><strong>12.75</strong></td><td><strong>14.70&nbsp;</strong></td></tr>
<tr><td>Pennsylvania</td><td>7.25</td><td>7.25</td></tr>
<tr><td>Rhode Island</td><td>11.50</td><td><strong>14.00</strong></td></tr>
<tr><td>South Carolina</td><td>...</td><td>...</td></tr>
<tr><td>South Dakota</td><td><strong>9.45</strong></td><td><strong>11.20</strong></td></tr>
<tr><td>Tennessee</td><td>...</td><td>...</td></tr>
<tr><td>Texas</td><td>7.25</td><td>7.25</td></tr>
<tr><td>Utah</td><td>7.25</td><td>7.25</td></tr>
<tr><td>Vermont</td><td><strong>11.75</strong></td><td><strong>13.67</strong></td></tr>
<tr><td>Virginia</td><td><strong>9.50</strong></td><td>12.00</td></tr>
<tr><td>Washington</td><td><strong>13.69</strong></td><td><strong>16.28</strong></td></tr>
<tr><td>West Virginia</td><td>8.75</td><td>8.75</td></tr>
<tr><td>Wisconsin</td><td>7.25</td><td>7.25</td></tr>
<tr><td>Wyoming</td><td>5.15</td><td>5.15</td></tr>
<tr><td>District of Columbia</td><td><strong>15.20</strong></td><td><strong>$17.50</strong></td></tr>
<tr><td>Guam</td><td><strong>8.75</strong></td><td>9.25</td></tr>
<tr><td>Puerto Rico</td><td>5.08-7.25(i)</td><td>9.50</td></tr>
<tr><td>U.S. Virgin Islands</td><td>10.50(j)</td><td>10.50(j)</td></tr>
</table>
<p><strong>Key:</strong></p>
<p>... - not applicable</p>
<p>N.A. - not available</p>
<p>(a) - under the Federal Fair Labor Standards Act (FLSA), the two rates shown in 1968, 1970, and 1976 reflect the former multiple-track minimum-wage system in effect from 1961 to 1978. The lower rate applied to newly covered persons brought under the act by amendments, whose rates were gradually phased in. A similar dual-track system was also in effect in certain years under the laws in Connecticut, Maryland, and Nevada.</p>
<p>(b) - For the years indicated, the laws in Arizona, Arkansas, California, Colorado, Kentucky, Minnesota, Ohio, Utah, and Wisconsin applied only to women and minors.</p>
<p>[c] - Rates applicable to employers of four or more.</p>
<p>(d) - Rates applicable to employers of six or more. In West Virginia, applicable to employers of six or more in one location.</p>
<p>(e) - Rates applicable to employers of two or more.</p>
<p>(f) - For the years 1988 to 1990, Minnesota had a two tier schedule with the higher rate applicable to employers covered by the FLSA and the lower rate to employers not covered by the FLSA.</p>
<p>(g) - Minnesota sets a lower rate for enterprises with annual receipts of less than $500,000 ($4.90, January 1, 1998-January 1, 2005). The dollar amount prior to September 1, 1997 was $362,500 ($4.00 - January 1, 1991-January 1, 1997); Montana sets a lower rate for businesses with gross annual sales of $110,000 or less ($4.00 - January 1, 1992-January 1, 2005); Ohio sets a lower rate for employers with gross annual sales from $150,000 to $500,000 ($3.35 - January 1, 1991-January 1, 2005) and for employers with gross annual sales under $150,000 ($2.50 - January 1, 1991-January 1, 2005); Oklahoma sets a lower rate for employers of fewer than 10 full-time employees at any one location and for those with annual gross sales of less than $100,000 ($2.00, January 1, 1991-January 1, 2005); and the U.S. Virgin Islands sets a lower rate for businesses with gross annual receipts of less than $150,000 ($4.30, January 1, 1991-January 1, 2005).</p>
<p>(h) - In the District of Columbia, wage orders were replaced by a statutory minimum wage on October 1, 1993. A $5.45 minimum rate remained in effect for the laundry and dry cleaning industry as the result of the grandfather clause.</p>
<p>(i) - In Puerto Rico, separate minimum rates are in effect for almost 350 non-farm occupations by industry Mandatory Decrees. Rates are higher than those in the range listed in effect in a few specific occupations. (i2) - The rate is 5.08/hour for those employees not covered by the Fair Labor Standards Act.</p>
<p>(j) - In the U.S. Virgin Islands, implementation of an indexed rate, which was to have started January 1, 1991, was delayed.</p>
<p><strong>Prepared By</strong>:</p>
<p><strong>Division of Fair Labor Standards Act and Child Labor</strong> <strong>Wage and Hour Division</strong> <strong>U.S. Department of Labor</strong></p>
<p>This document was last revised in January 2025.</p>
"""
FEDERAL = """\
<table><caption><strong>Minimum hourly wage of workers in jobs first covered by</strong></caption>
<tr><th>Effective Date</th><th>1938 Act <sup>1&nbsp;</sup></th><th>1961 Amendments <sup>2&nbsp;</sup></th><th>1966 and Subsequent<br>Amendments <sup>3&nbsp;</sup></th></tr>
<tr><td>Oct 24, 1938</td><td>$0.25</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>Oct 24, 1939</td><td>$0.30</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>Oct 24, 1945</td><td>$0.40</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>Jan 25, 1950</td><td>$0.75</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>Mar 1, 1956</td><td>$1.00</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>Sep 3, 1961</td><td>$1.15</td><td>$1.00</td><td>&nbsp;</td></tr>
<tr><td>Sep 3, 1963</td><td>$1.25</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>Sep 3, 1964</td><td>&nbsp;</td><td>$1.15</td><td>&nbsp;</td></tr>
<tr><td>Sep 3, 1965</td><td>&nbsp;</td><td>$1.25</td><td>&nbsp;</td></tr>
<tr><td>Feb 1, 1967</td><td>$1.40</td><td>$1.40</td><td>Nonfarm - $1.00, Farm - $1.00</td></tr>
<tr><td>Feb 1, 1968</td><td>$1.60</td><td>$1.60</td><td>Nonfarm - $1.15, Farm - $1.15</td></tr>
<tr><td>Feb 1, 1969</td><td>&nbsp;</td><td>&nbsp;</td><td>Nonfarm - $1.30, Farm - $1.30</td></tr>
<tr><td>Feb 1, 1970</td><td>&nbsp;</td><td>&nbsp;</td><td>Nonfarm - $1.00</td></tr>
<tr><td>Feb 1, 1971</td><td>&nbsp;</td><td>&nbsp;</td><td>Nonfarm - $1.60</td></tr>
<tr><td>May 1, 1974</td><td>$2.00</td><td>$2.00</td><td>Nonfarm - $1.90, Farm - $1.60</td></tr>
<tr><td>Jan. 1, 1975</td><td>$2.10</td><td>$2.10</td><td>Nonfarm - $2.00, Farm - $1.80</td></tr>
<tr><td>Jan 1, 1976</td><td>$2.30</td><td>$2.30</td><td>Nonfarm - $2.20, Farm - $2.00</td></tr>
<tr><td>Jan 1, 1977</td><td>&nbsp;</td><td>&nbsp;</td><td>Nonfarm - $2.30, Farm - $2.20</td></tr>
<tr><td>Jan 1, 1978</td><td>$2.65 for all covered, nonexempt workers</td><td>$2.65 for all covered, nonexempt workers</td><td>$2.65 for all covered, nonexempt workers</td></tr>
<tr><td>Jan 1, 1979</td><td>$2.90 for all covered, nonexempt workers</td><td>$2.90 for all covered, nonexempt workers</td><td>$2.90 for all covered, nonexempt workers</td></tr>
<tr><td>Jan 1, 1980</td><td>$3.10 for all covered, nonexempt workers</td><td>$3.10 for all covered, nonexempt workers</td><td>$3.10 for all covered, nonexempt workers</td></tr>
<tr><td>Jan 1, 1981</td><td>$3.35 for all covered, nonexempt workers</td><td>$3.35 for all covered, nonexempt workers</td><td>$3.35 for all covered, nonexempt workers</td></tr>
<tr><td>Apr 1, 1990 <sup>4&nbsp;</sup></td><td>$3.80 for all covered, nonexempt workers</td><td>$3.80 for all covered, nonexempt workers</td><td>$3.80 for all covered, nonexempt workers</td></tr>
<tr><td>Apr 1, 1991</td><td>$4.25 for all covered, nonexempt workers</td><td>$4.25 for all covered, nonexempt workers</td><td>$4.25 for all covered, nonexempt workers</td></tr>
<tr><td>Oct 1, 1996</td><td>$4.75 for all covered, nonexempt workers</td><td>$4.75 for all covered, nonexempt workers</td><td>$4.75 for all covered, nonexempt workers</td></tr>
<tr><td>Sep 1, 1997 <sup>5&nbsp;</sup></td><td>$5.15 for all covered, nonexempt workers</td><td>$5.15 for all covered, nonexempt workers</td><td>$5.15 for all covered, nonexempt workers</td></tr>
<tr><td>Jul 24, 2007</td><td>$5.85 for all covered, nonexempt workers</td><td>$5.85 for all covered, nonexempt workers</td><td>$5.85 for all covered, nonexempt workers</td></tr>
<tr><td>Jul 24, 2008</td><td>$6.55 for all covered, nonexempt workers</td><td>$6.55 for all covered, nonexempt workers</td><td>$6.55 for all covered, nonexempt workers</td></tr>
<tr><td>Jul 24, 2009</td><td>$7.25 for all covered, nonexempt workers</td><td>$7.25 for all covered, nonexempt workers</td><td>$7.25 for all covered, nonexempt workers</td></tr>
</table>
"""
PAGES = {
    c.STATE_PAGE: STATES,
    c.TABLE_PAGE: BOTH,
    c.TIPPED_PAGE: TIPPED,
    c.HISTORY_PAGE: HISTORY,
    c.FEDERAL_PAGE: FEDERAL,
}
