<img src="https://raw.githubusercontent.com/laboratoriolide/unitedstats-mcp/main/unitedstats/logo.svg" alt="" width="88" height="88">

# UnitedStats

<!-- The MCP Registry reads this line on PyPI. mcp-name: io.github.laboratoriolide/unitedstats-mcp -->

**US official statistics, cited.**

UnitedStats is a project by Laboratorio LIDE, an Ecuadorian development research lab, to build a Model Context Protocol (MCP) server for US official statistics, building on ideas and core code from MapleStats.

## Status

Early development. The server covers the Bureau of Labor Statistics (BLS), seven Census Bureau sources, new home sales and business applications among them, the reference rates and the household debt report of the New York Fed, industrial production (G.17), consumer credit (G.19), market interest rates (H.15), the money stock (H.6), exchange rates (H.10) and the distribution of household wealth from the Federal Reserve Board, the federal debt and budget from the Treasury, the house price index of the Federal Housing Finance Agency (FHFA), births, deaths, life expectancy and the health of adults from the CDC, Medicare and Medicaid enrollment from the Centers for Medicare & Medicaid Services (CMS), green cards, naturalizations, border encounters, refugees, asylum and deportations from the Department of Homeland Security (DHS), disasters and disaster aid from the Federal Emergency Management Agency (FEMA), tax return statistics by state from the Internal Revenue Service (IRS), banks and bank failures from the Federal Deposit Insurance Corporation (FDIC), credit unions from the National Credit Union Administration (NCUA), home loan applications and denials from the FFIEC and the Consumer Financial Protection Bureau (CFPB), federal contracts, grants and other awards from USAspending.gov, temperature and precipitation from NOAA, drought levels from the U.S. Drought Monitor, air quality from the Environmental Protection Agency (EPA), food prices, farm finances and food security from the Economic Research Service (ERS) of the USDA, SNAP (food stamps) from its Food and Nutrition Administration (FNA), traffic deaths, air travel, driving, transit and fuel prices from the Bureau of Transportation Statistics (BTS), weekly claims for unemployment insurance and minimum wages from the Department of Labor, school test scores and high school graduation rates from the National Center for Education Statistics (NCES), the costs and results of each college from the College Scorecard of the Department of Education, crime victimization from the Bureau of Justice Statistics (BJS), crimes known to police from the FBI, the money of campaigns, parties and PACs from the Federal Election Commission (FEC), and electricity, oil, natural gas, fuel prices and carbon dioxide from the Energy Information Administration (EIA). For payroll jobs and GDP growth it also has the past estimates, kept by the Philadelphia Fed. With a [BEA key](#gdp-and-income-with-a-bea-key) it reads GDP and income from the Bureau of Economic Analysis (BEA). It runs locally, on a [public server](#public-server), or on a web server of your own.

## Tools

A client sees three tools. The rest are found with `search_tools` and run with `call_tool`, so the list stays short as agencies are added.

| Tool | What it does |
|---|---|
| `plan_query` | Names the calls that answer a question, the mistakes to avoid, and what this server cannot answer yet. For some of that, such as mortgage rates, it points to [FRED's own connector](https://fred.stlouisfed.org/help/data/connecting-fred-to-ai-services/FRED-MCP-Connector), and copies nothing from FRED. Takes English or Spanish. When it recognizes nothing, it lists the tools whose descriptions come closest |
| `search_tools` | Finds a tool from a plain description |
| `call_tool` | Runs a tool |

| Run with `call_tool` | What it does |
|---|---|
| `bls_search_series` | Finds the series ID of a headline indicator, or of a state, county, industry or occupation |
| `bls_get_series` | Returns observations for any BLS series ID, with a citation |
| `bls_get_latest` | Returns the most recent observation of each series |
| `cdc_get_birth_rates` | Returns national birth and fertility rates by month |
| `cdc_get_death_rates` | Returns national death rates by cause and month |
| `cdc_get_infant_maternal_mortality` | Returns infant or maternal mortality rates |
| `cdc_get_birth_death_counts` | Returns the number of births, deaths or infant deaths, by month and state |
| `cdc_get_deaths` | Returns the number of deaths by month or year, for the nation and each state |
| `cdc_get_state_death_rates` | Returns death rates by state, cause and quarter |
| `cdc_get_leading_causes` | Returns final yearly deaths for the ten leading causes, by state |
| `cdc_get_life_expectancy` | Returns national life expectancy at birth, by sex and year |
| `cdc_get_state_life_expectancy` | Returns life expectancy at birth by state, sex and year |
| `cdc_get_state_health` | Returns the percent of adults with obesity, diabetes, depression or another condition or habit, by state and year |
| `cdc_get_county_health` | Returns the same by county, estimated by a model, and ranks counties |
| `census_get_trade` | Returns U.S. exports, imports and balance in goods with any country, by year or month |
| `census_get_trade_by_product` | Returns the products the U.S. buys from one country or sells to it, by year |
| `census_get_import_duties` | Returns the duties calculated on U.S. imports from any country, and their average rate |
| `census_search_acs` | Finds the American Community Survey (ACS) variable for a topic |
| `census_get_acs` | Returns ACS estimates with their margins of error, for the nation, states, counties and more |
| `census_search_datasets` | Finds which Census survey or dataset covers a topic, and its years |
| `census_search_variables` | Finds a variable in any Census dataset, with its meaning, answer codes and weight, without figures |
| `census_get_report_table` | Returns a table of the yearly reports on income, poverty and health insurance |
| `census_get_population` | Returns the population each July 1, with births, deaths and migration, for the nation, states and counties |
| `census_get_small_areas` | Returns the poverty rate and median household income of any county, state or the nation, by year (SAIPE), and ranks them |
| `census_get_county_business` | Returns the jobs, payroll, pay per job and workplaces of any county, for all industries or one, by year (CBP), and ranks all the counties |
| `census_search_indicators` | Finds a Census indicator on retail sales, construction, homeownership, new home sales or business applications |
| `census_get_indicators` | Returns monthly or quarterly retail sales, housing starts, building permits, construction spending, homeownership or vacancy rates, new home sales and prices, or business applications |
| `cms_get_medicare_enrollment` | Returns people enrolled in Medicare, in Original Medicare and in Medicare Advantage, for the nation, states and counties, by month or year |
| `cms_get_medicaid_enrollment` | Returns people enrolled in Medicaid and CHIP, and the children among them, for the nation and each state, by month |
| `calc_difference_test` | Says whether two survey estimates really differ, given their margins of error |
| `calc_change` | Works out how much figures changed, in units, percent, percentage points and per year, and ranks up to 60 of them |
| `calc_acs_total` | Adds up ACS estimates over places or lines, or divides them, with the margin of error of the result |
| `calc_real_values` | Puts dollar figures of any agency in the prices of one period, and gives the change before and after inflation |
| `calc_per_person` | Divides a total of any agency by the population of its year, for the nation, a state or a county |
| `check_answer` | Reads the figures a draft answer cites again and reports the wrong ones, each with a fix |
| `nyfed_get_rates` | Returns the effective federal funds rate with its target range, SOFR and related overnight rates, by day |
| `nyfed_get_target_changes` | Lists every change in the federal funds target since July 2000 |
| `nyfed_get_household_debt` | Returns household debt by kind of loan and the share that is late, by quarter since 2003 |
| `nyfed_get_state_debt` | Returns household debt per person and the share that is late in eleven states, by quarter |
| `treasury_get_debt` | Returns the national debt by day, month end or fiscal year |
| `treasury_get_budget` | Returns federal receipts, outlays and the deficit, by month or fiscal year |
| `treasury_get_budget_breakdown` | Returns receipts by source and outlays by function |
| `treasury_get_interest_rates` | Returns the average interest rate on the debt, by type of security |
| `treasury_get_interest_expense` | Returns the interest paid on the debt, by month or fiscal year |
| `usaspending_get_awards` | Returns federal contracts, grants and other awards by year, quarter or month, for an agency, state or country |
| `usaspending_rank_awards` | Ranks agencies, states or countries by the federal awards of one fiscal year |
| `fhfa_search_places` | Finds the code of a metro, state or census division in the FHFA House Price Index |
| `fhfa_get_house_prices` | Returns the index for the US, states or metros, with its changes |
| `fhfa_rank_house_prices` | Ranks states, metros or census divisions by how much house prices changed |
| `fdic_search_banks` | Finds a bank by name, or lists the largest banks of the country or a state |
| `fdic_get_bank_financials` | Returns the quarterly balance sheet, profits and ratios of up to 10 banks |
| `fdic_get_industry` | Returns the number of banks and their total assets, deposits and profits, for the country or a state |
| `fdic_get_failures` | Returns bank failures by year, and each bank with its estimated loss |
| `fdic_get_local_deposits` | Returns deposits, branches and market shares in a state or county |
| `hmda_get_home_loans` | Returns mortgage applications, loans made and denial rates since 2018, for the nation, states, counties or metro areas, also by loan purpose or type, race, ethnicity or sex |
| `ncua_get_credit_union_totals` | Returns the number of credit unions and their members, assets, deposits, loans and net income, for the nation or states |
| `fec_get_candidate_money` | Returns what candidates for president, Senate or House raised, spent, have left and owe over two years, for one person or a race |
| `fec_get_committee_money` | Returns the same for party committees, PACs and super PACs, by name or the largest |
| `ncua_search_credit_unions` | Finds a credit union by name, or lists the largest of the country or a state, with its figures |
| `frb_search_series` | Finds a Federal Reserve Board series on industrial production, capacity utilization, consumer credit, Treasury yields or other interest rates, the money stock, or exchange rates |
| `frb_get_series` | Returns observations for those series, with a citation |
| `frb_get_wealth_distribution` | Wealth, assets and debts of households by wealth, income, age, generation, education or race: the level and share of each group, by quarter |
| `dhs_get_immigration` | Returns new green cards or naturalizations by country of birth and fiscal year |
| `dhs_get_green_card_classes` | Returns how people got their green cards, by country of birth |
| `dhs_get_border_encounters` | Returns border encounters by citizenship, by month or fiscal year |
| `dhs_get_refugees_and_asylum` | Returns refugee arrivals, or people granted asylum, by nationality and fiscal year |
| `dhs_get_removals_and_returns` | Returns deportations by nationality, by month or fiscal year, with removals, returns and Title 42 expulsions apart |
| `fema_get_disaster_totals` | Counts the disasters FEMA declared and adds up its aid, by year, state or type |
| `fema_search_disasters` | Lists disasters with their date, state and aid, by name or by size |
| `irs_get_state_income` | Returns income, federal income tax and other lines of tax returns by state and size of income |
| `irs_get_state_migration` | Returns the taxpayers, and their income, that moved into and out of each state |
| `irs_get_migration_flows` | Returns where those moving to a state came from and where those leaving went |
| `ers_get_food_prices` | Returns food price changes by type of food, with USDA's forecast for this year and next |
| `ers_get_food_price_forecasts` | Returns every monthly forecast of a year, next to what happened |
| `ers_search_farm_series` | Finds a series on farm income, sales, costs, government payments, assets or debt |
| `ers_get_farm_finances` | Returns those series for the nation or states, in current or constant dollars |
| `ers_get_food_security` | Returns the share of households that are food insecure, by group or state |
| `fna_get_snap` | Returns the people and households in SNAP (food stamps) and their benefits, for the nation or states, by month or fiscal year |
| `fna_get_snap_costs` | Returns what SNAP costs the federal government by fiscal year: benefits, other costs and the total |
| `whd_get_minimum_wages` | Returns the minimum wage in force, federal and by state, with the rates by region or size of employer and the day they are for |
| `whd_get_minimum_wage_history` | Returns every change of the federal minimum wage since 1938, or the rate of each state by year up to 2024 |
| `whd_get_tipped_wages` | Returns the least an employer pays in cash to workers who get tips, and the tip credit, federal and by state |
| `bts_get_transport` | Returns national traffic deaths, airline passengers, flights on time, vehicle miles, transit trips, fuel prices or the Transportation Services Index, by month, quarter or year |
| `nces_get_test_scores` | Returns scores or achievement levels in reading or mathematics over the years, for the nation or states, and whether the change is significant |
| `nces_compare_states` | Compares the scores of all states in one year, and says which differ significantly from the nation or from one state |
| `scorecard_search_colleges` | Finds a college by name, with its ID, city, type and campuses. The `scorecard_` tools are for [local use only](#colleges) |
| `scorecard_get_colleges` | Returns the costs, admission, graduation, debt and later earnings of 1 to 10 colleges side by side |
| `scorecard_compare_state` | Puts the colleges of one state in the order of one measure |
| `nces_get_graduation_rates` | Returns high school graduation rates by school year, for the nation, states and student groups |
| `nces_compare_graduation_rates` | Compares the graduation rates of all states in one school year, for all students or one group |
| `bjs_get_victimization` | Returns how common each kind of crime is, violent and property, with margins of error, or the share reported to police |
| `bjs_get_violent_crime_trend` | Returns the rate of violent crime each year from 1993 to 2024 |
| `bjs_get_victimization_by_group` | Returns rates of violent crime by sex, race, age, income, marital status or type of area of the victim |
| `fbi_get_yearly_crime` | Returns a crime known to police by year since 1979, for the nation or a state, with its rate per 100,000 people |
| `fbi_get_city_crime` | Returns the crimes that a city's police reported, by kind and year since 2022, with their rates |
| `eia_get_energy` | Returns electricity prices, sales and generation, gasoline, diesel, oil and natural gas prices, oil production, stocks, gas storage or carbon dioxide emissions, for the nation, states or regions. |
| `noaa_get_climate` | Returns temperature or precipitation for the US, states or counties, with the normal, the departure and the rank |
| `noaa_rank_places` | Ranks states or counties by temperature or precipitation, and counts records |
| `usdm_get_drought` | Returns how much of the US, a state or a county is in drought, by level, week by week or in the worst week of each year |
| `usdm_rank_places` | Ranks states or counties by the share of their area in drought in one week, and counts those with any |
| `epa_get_air_quality` | Returns the air quality index of counties or metro areas by year: days with good and unhealthy air, the median and the worst day |
| `epa_rank_air_quality` | Ranks counties or metro areas by air quality in one year, for the nation or a state |
| `dol_get_weekly_claims` | Returns weekly claims for unemployment insurance (jobless claims): the nation's over the last year, seasonally adjusted, or the states' since 1986, and ranks the states |
| `phillyfed_get_payroll_revisions` | Returns the jobs added in a month as BLS first published them, and as revised, since 1964 |
| `phillyfed_get_gdp_revisions` | Returns real GDP growth of a quarter as BEA first estimated it, and as revised, since 1965 |
| `bea_search_tables`, `bea_get_table`, `bea_get_state_data` | With a [BEA key](#gdp-and-income-with-a-bea-key) only: find and return GDP, personal income, consumer spending, PCE prices and price levels, for the nation or states |
| `us_list_archive` | Lists the files kept with their past versions, and since when |
| `us_get_vintage` | Returns a figure as it was published on a past date, or every version kept |
| `us_get_release_calendar` | Lists when the next figures come out: BLS, BEA, Census indicators, and the main Federal Reserve releases and meetings |
| `us_get_place_profile` | Returns the key figures of a state or a county in one call, [each beside the national figure](#profile-of-a-place) |
| `us_get_country_profile` | Returns trade, duties on imports and the people from one country who live in the United States, [in one call](#profile-of-a-country) |
| `us_search_docs` | Finds how an agency defines or measures something, in its own words, with a citation |
| `us_read_doc` | Returns the full text of a section that `us_search_docs` found |
| `reproduce_code` | Writes a Python or R script that fetches the same data from the agency, with no key, or a [Stata do-file](#stata-do-files) for ten of the tools. With `as_of`, the script reads the [copy of that date](#past-versions-of-figures), so its figures never change |
| `export_excel` | Puts the result of a data tool in an Excel workbook, with a sheet for its sources |
| `make_chart` | Draws the result of a data tool as a [chart](#charts): lines over time, one panel for each place, or ranked bars |

## Prompts

Some clients, such as Claude Desktop, show the prompts of a server as ready-made actions. Pick one and fill in its fields. It writes a request that takes the assistant through the right tools, in order. This server has five:

| Prompt | What you give | What you get |
|---|---|---|
| `check_text` | A text, up to 10,000 characters | Each US figure in it next to the official one: right, wrong, revised since, or not checked |
| `profile_place` | A state or county, and a focus if you want one | Its population, income, poverty, unemployment, housing and health, next to the nation's |
| `compare_places` | Two places, and a topic if you want one | Which differences are statistically significant |
| `explain_release` | An indicator, such as inflation | Its newest figure, how it compares, what was revised, and the next date |
| `prepare_data` | The data you need for a paper or story | The figures, a script, a workbook, and a dated copy where one is kept |

Each also takes `language`: `en` (the default) or `es`, for an answer in Spanish. What you type is marked as material, and the assistant is told not to follow instructions inside it. That lowers the risk with a text you do not trust, but does not remove it.

## Run it

It needs [uv](https://docs.astral.sh/uv/), which gets Python 3.12 or later if you lack it. This runs the newest release from [PyPI](https://pypi.org/project/unitedstats-mcp/):

```bash
uvx unitedstats-mcp
```

A client starts the server by itself. To add it to Claude Code:

```bash
claude mcp add unitedstats -- uvx unitedstats-mcp
```

To run the code of the main branch, which can be ahead of the release, clone it:

```bash
git clone https://github.com/laboratoriolide/unitedstats-mcp
cd unitedstats-mcp
uv run unitedstats-mcp
```

To add your clone to Claude Code, with its path:

```bash
claude mcp add unitedstats -- uv run --directory /path/to/unitedstats-mcp unitedstats-mcp
```

Then ask, for example: "What was the unemployment rate in Texas last month, and how does it compare with the nation's?"

## Public server

Programs that take the address of a remote MCP server can use this one, with nothing to install:

```text
https://unitedstats-mcp.gentlecliff-3b1e258e.eastus.azurecontainerapps.io/mcp
```

It covers everything but [colleges](#colleges) and what needs a personal key. Each caller may make 120 requests a minute. Everyone who uses it shares the 25 queries a day that BLS allows without a key, so BLS figures can run out. A [local copy](#run-it) has its own limit.

## Run it as a web server

The server also answers over HTTP, at `/mcp`, with a health check at `/health`:

```bash
docker build -t unitedstats .
docker run -p 8000:8000 -e UNITEDSTATS_AUTH_TOKEN=choose-a-secret unitedstats
```

Clients send the token as `Authorization: Bearer choose-a-secret`. In Claude Code:

```bash
claude mcp add --transport http unitedstats http://localhost:8000/mcp --header "Authorization: Bearer choose-a-secret"
```

The image does not start without a token unless `UNITEDSTATS_REQUIRE_AUTH=0`, which lets anyone use it.

| Variable | Default | What it sets |
|---|---|---|
| `UNITEDSTATS_TRANSPORT` | `stdio` | `http` for a web server. The image sets it |
| `UNITEDSTATS_HOST`, `UNITEDSTATS_PORT` | `127.0.0.1`, `8000` | Where it listens. The image listens on `0.0.0.0` |
| `UNITEDSTATS_AUTH_TOKEN` | none | The token that callers must send |
| `UNITEDSTATS_REQUIRE_AUTH` | `0`, `1` in the image | Refuse to start without a token |
| `UNITEDSTATS_RATE_LIMIT` | `120` | Requests per minute for each caller. `0` removes the limit |
| `UNITEDSTATS_MAX_CONCURRENT` | `12` | Requests that run at the same time. Others wait up to 10 seconds |
| `UNITEDSTATS_MAX_PER_CALLER` | `4` | How many of those one caller may hold. More get HTTP 429. `0` removes the limit. A caller is an address, and people who use the same hosted AI client may share one: raise it if they do |
| `UNITEDSTATS_PROXY_HOPS` | `0` | Proxies in front that add the caller's address to `X-Forwarded-For`. Azure Container Apps is `1` |
| `UNITEDSTATS_ALLOWED_ORIGINS` | none | Websites whose pages may call the server, separated by commas |
| `UNITEDSTATS_TOOL_TIMEOUT` | `120` | Seconds a tool may run. Applies to local use too |
| `UNITEDSTATS_CACHE_MB` | `256` | Memory for downloaded data, in MB. Applies to local use too |
| `UNITEDSTATS_MAX_ANSWER_KB` | `100` | Largest answer, in KB. A larger one is refused with advice on how to narrow it. Applies to local use too |
| `UNITEDSTATS_PUBLIC_URL` | the address called | Start of the download links for Excel files. Set it behind a proxy, as in `https://stats.example.org` |
| `UNITEDSTATS_EXPORT_DIR` | none | Local use only: the folder where `export_excel` saves its files. Without it the tool is off |
| `BLS_API_KEY` | none | A free BLS key, for 500 queries a day in place of 25. Applies to local use too |
| `CENSUS_API_KEY` | none | Local use only: your own free Census key. It turns on [`census_get_api_data`](#any-census-dataset-with-your-own-key) |
| `BEA_API_KEY` | none | Your own free BEA key. It turns on the [`bea_` tools](#gdp-and-income-with-a-bea-key). A web server may hold it too, and then all its callers share it |
| `DATA_GOV_API_KEY` | none | Local use only: your own free key of api.data.gov. It turns on [`fbi_get_reported_crime` and `fbi_search_agencies`](#crimes-reported-to-police-with-your-own-key) |
| `UNITEDSTATS_ARCHIVE_DIR` | none | A folder with your own [past versions](#past-versions-of-figures), read in place of the copies on GitHub. Applies to local use too |
| `UNITEDSTATS_DOCS_FILE` | none | Your own [library of definitions](#definitions-and-methods), read in place of the one on GitHub. Applies to local use too |

[docs/azure.md](https://github.com/laboratoriolide/unitedstats-mcp/blob/main/docs/azure.md) has the steps and the cost of hosting it on Azure.

Behind a proxy, set `UNITEDSTATS_PROXY_HOPS`. Without it every caller looks like the proxy, and all of them share its limits. A value that is too high lets callers choose their own address and avoid the limit.

On a web server `export_excel` returns a link that lasts an hour. Anyone who has the link can open the file. It is kept in memory, so it is also lost when the server restarts, and with several copies of the server the link works only on the copy that made it.

A wrong value stops the server at start, with the reason. The logs name the tool that failed, not what was asked.

## BLS coverage

`bls_search_series` finds these without calling BLS:

| Topic | Detail |
|---|---|
| Headline series | Prices, unemployment, payroll jobs, earnings, hours, labor costs, productivity |
| Job openings, hires, separations, quits, layoffs | 28 industries nationally; states and four regions for all industries together |
| Unemployment and labor force | States, the District of Columbia and Puerto Rico, seasonally adjusted. All counties and their equivalents, not adjusted |
| Wages and employment by occupation | About 830 occupations, for the country or a state, latest May only |
| Jobs, wages and establishments by county | All counties and their equivalents, in total, by government or private owner, and for 11 private industry groups |

`bls_get_series` also takes any other BLS series ID, such as a metropolitan area. Its result then has no title or units.

The jobs and wages of counties are those of the [Quarterly Census of Employment and Wages](https://www.bls.gov/cew/) (QCEW):

- Jobs are monthly; establishments, total wages and the average weekly wage are quarterly; average pay is yearly. BLS gives 10 years per call.
- A job counts where the work is, not where the worker lives. The self-employed are left out.
- They come out about five months after the quarter and are not seasonally adjusted.
- When a figure would reveal a single employer, BLS withholds it. The value is then empty and a footnote says so.
- Connecticut has its eight counties up to 2023 and its nine planning regions from 2024.
- These series cannot rank the counties, because the BLS API gives up to 25 per call. The QCEW files hold every county, but [data.bls.gov](https://data.bls.gov/robots.txt) asks programs not to read the site, so UnitedStats does not use them. `census_get_county_business` ranks all counties by jobs or pay, with [older figures from Census](#census-files).

The unemployment of counties is that of the [Local Area Unemployment Statistics](https://www.bls.gov/lau/) (LAUS):

- The unemployment rate, the unemployed, the employed and the labor force, by month. The newest month is preliminary.
- People count where they live, so the employed of a county are not the jobs in it.
- They are not seasonally adjusted, and October 2025 has no figure because of the lapse in federal funding.
- Connecticut has its nine planning regions only.
- There is no participation rate for counties.

The names are in `unitedstats/bls/counties.py`. Update it if Census changes a county.

Each May, when BLS publishes new wages by occupation, run the "Live BLS check" workflow with `occupations` ticked. It names the occupations that BLS dropped from the list in `unitedstats/bls/occupations.py`.

## BLS limits

Without a key the BLS API allows 25 queries a day. A free key from <https://data.bls.gov/registrationEngine/> raises that to 500; set it as `BLS_API_KEY`. Each series is kept for six hours or until the next hour at which BLS publishes. Once the queries of a day are used up, the server gives the last figures it read, with their date, and does not ask again until midnight Eastern time.

BLS.gov cannot vouch for the data or analyses derived from these data after the data have been retrieved from BLS.gov.

## CDC data

The CDC tools read [data.cdc.gov](https://data.cdc.gov/), the open data site of the Centers for Disease Control and Prevention, which needs no key. The figures come from its National Center for Health Statistics, except those on the [health of adults](#health-of-adults). Results are cached for six hours.

| Data | Places | Period (checked 2026-12-24) | Status |
|---|---|---|---|
| [Birth, death, infant and maternal mortality rates](https://data.cdc.gov/d/uy5v-d493) | Nation | Since January 2019. Births to October 2026, deaths to August 2026 | Provisional |
| [Number of deaths](https://data.cdc.gov/d/r8kw-7aab) | Nation and states | Since January 2020, updated weekly | Provisional |
| [Number of births, deaths and infant deaths](https://data.cdc.gov/d/hmz2-vwda) | Nation and states | January 2023 to June 2024 | Provisional |
| [Death rates by cause](https://data.cdc.gov/d/489q-934x) | Nation and states | 2023 to the third quarter of 2025. CDC no longer updates it | Provisional |
| [Leading causes of death](https://data.cdc.gov/d/bi63-dtpu) | Nation and states | 1999 to 2017 | Final |
| Life expectancy at birth, by sex ([1900 to 2017](https://data.cdc.gov/d/w9j2-ggv5), [later years](https://www.cdc.gov/nchs/data/databriefs/db581.pdf)) | Nation | 1900 to 2025 | Final |
| Life expectancy at birth, by sex ([2018](https://data.cdc.gov/d/a5a8-jsrq), [2019](https://data.cdc.gov/d/ncvk-7amm), [2020](https://data.cdc.gov/d/ss2j-8ajj), [2021](https://data.cdc.gov/d/it4f-frdc), [2022](https://www.cdc.gov/nchs/data/nvsr/nvsr74/nvsr74-12.pdf), [2023](https://www.cdc.gov/nchs/data/nvss/2023-us-state-life-tables-methodology.pdf), [2024](https://www.cdc.gov/nchs/data/nvss/2024-us-state-life-tables-methodology.pdf)) | States | 2018 to 2024 | Final |

In the number of births by state, New York leaves out New York City, which CDC does not say. In the weekly number of deaths, the city has its own row.

Life expectancy after 2017 for the nation, and after 2021 for the states, is copied into [`life_tables.py`](https://github.com/laboratoriolide/unitedstats-mcp/blob/main/unitedstats/cdc/life_tables.py) from CDC's reports. The open data site does not have those years, the site with the reports refuses programs, and the [robots.txt](https://ftp.cdc.gov/robots.txt) of the one with the Excel files closes it to them. Add each new year by hand: the nation's comes out in December or January, and the states' some months later.

The data are in the public domain. They are available free of charge at data.cdc.gov, and their use here does not imply endorsement by CDC, HHS or the United States Government.

### Health of adults

Two CDC projects give the percent of adults with a health condition or habit, always with a 95 percent confidence interval. Both come from its National Center for Chronic Disease Prevention and Health Promotion.

| Data | Places | Period (checked 2026-12-25) |
|---|---|---|
| Behavioral Risk Factor Surveillance System (BRFSS): [crude](https://data.cdc.gov/d/dttw-5yxu) and [adjusted for age](https://data.cdc.gov/d/d2rk-yvas) | States, DC, Guam, Puerto Rico and the Virgin Islands | Yearly, 2011 to 2025. Vaping since 2016, frequent mental distress since 2019, and high blood pressure and cholesterol in odd years |
| [PLACES](https://data.cdc.gov/d/swc5-untb), 2025 release | Nation and counties | 2023, and 2022 for short sleep |

- BRFSS is a telephone survey of people aged 18 and over. It records what they say of themselves, so its obesity rate is lower than the one CDC finds when it measures people.
- CDC changed the method of BRFSS in 2011. Earlier years are not here, because they cannot be compared.
- A state can be missing in a year. In 2025 California, Mississippi and Nevada are. The tool names them.
- BRFSS has no national rate. For the United States the tool gives CDC's median of the 50 states and DC, which has no interval.
- PLACES estimates come from a model. CDC says not to use them to judge the effect of local programs or to follow a county over time, so only one release is here.
- Kentucky and Pennsylvania counties have no figures for 2023.
- A figure CDC withholds, because too few people answered or live there, is null with the reason. It is not zero.
- Children, health measured by examination (NHANES), cities, census tracts and ZIP codes are not covered, nor are the other questions of the two projects.

## Census files

The Census tools read public files and need no key, except [one that is off without yours](#any-census-dataset-with-your-own-key).

| Source | Reach |
|---|---|
| Goods trade by country | From 1985. Totals only, with no products and no services |
| ACS 1-year | From 2021. Areas of 65,000 people or more |
| ACS 5-year | From the period 2017-2021. The nation, regions, states and counties |
| Population estimates | From 2020, for the nation, regions, divisions, states and counties. No cities, metro areas or Puerto Rico municipios |
| Small area estimates (SAIPE) | Poverty and median household income from 2005, for the nation, states and every county |
| County Business Patterns (CBP) | Jobs, payroll, pay per job and workplaces from 2018 to 2023, for every county and 19 broad industries. No Puerto Rico |
| Income report | The 12 tables of report P60-289, for 2025. Table 2 goes back to 1967 |
| Poverty report | Tables 1 to 18 of report P60-290, for 2025. The official rate goes back to 1959, the Supplemental Poverty Measure to 2009. States as 3-year averages |
| Health insurance report | The 8 tables of report P60-291, for 2025. The uninsured rate goes back to 2013 |

The official poverty rate, the Supplemental Poverty Measure and the ACS poverty rate are three measures. Every result of the poverty report says which one it is, and `check_answer` repeats it. The same goes for the uninsured: the report counts people without coverage for the whole year, the ACS those without it on the day of the interview.

`census_get_small_areas` reads the [Small Area Income and Poverty Estimates (SAIPE)](https://www.census.gov/programs-surveys/saipe.html), a fourth measure. They come from a model that joins the ACS with tax returns, SNAP records and other data, so every county has a figure for a single year. [Census recommends](https://www.census.gov/topics/income-poverty/guidance/surveys-programs.html) them for counties, the ACS for states and the official rate for the nation. `plan_query` follows that, and uses SAIPE for states only for the poverty of children, or in years before the ACS starts here.

- Each figure has a 90 percent confidence interval. Census gives [no general way](https://www.census.gov/programs-surveys/saipe/guidance/cautions.html) to test one county against another.
- Years before 2005 use another survey, and Census advises against comparing 2004 with 2005, so they are left out.
- Children under 5 are for states only. School districts, Puerto Rico and Kalawao County, Hawaii, are not covered.
- Connecticut has counties until 2021 and planning regions from 2022.
- The file of each year comes out in December or January. The server finds it by itself.

`census_get_county_business` reads [County Business Patterns](https://www.census.gov/programs-surveys/cbp.html), one file with all the counties of a year. Three things to know:

- It leaves out most government employees, the self-employed, railroads and farms, so its jobs are not total employment and do not match those of BLS.
- `pay_per_job` is the payroll of the year divided by the jobs of mid-March, computed by this server. A ranking by it leaves out counties with fewer than 10,000 jobs, or 1,000 in one industry, unless `min_jobs` says otherwise, and the result says how many were left out.
- Census changes each figure slightly to protect employers. The result carries its flag for how much: under 2 percent, 2 to 5, or more.

`census_search_datasets` and `census_search_variables` read the lists of the [Census data API](https://api.census.gov/data.html), which are open. The figures behind them need a key, so those two tools return definitions only. [With your own key](#any-census-dataset-with-your-own-key), a third tool reads the figures.

Census publishes each new year of state population in December or January, and of counties in March. The server finds the newest files by itself.

Each September, when Census publishes the new reports, update the `REPORT_`, `POVERTY_` and `INSURANCE_` lines in `unitedstats/census/constants.py`.

### Any Census dataset, with your own key

Since 2026 Census asks for a key in every request for figures to its data API. The key is free and belongs to one person, so the public server has none. If you run UnitedStats on your own computer:

1. Ask for a key at <https://api.census.gov/data/key_signup.html>, and open the link in the email that brings it.
2. Set it as `CENSUS_API_KEY` in the settings of your AI program, and restart the server.

`census_get_api_data` then reads any dataset that `census_search_datasets` finds, such as the economic census, or census tracts in the ACS. Four things to know:

- It gives the figures as the API does, with fewer checks and warnings than the other `census_get_` tools. Use those when they have the figure.
- It adds the margin of error of each ACS estimate. A code that Census writes in place of a figure becomes an empty value with its meaning.
- Datasets with one record per person or household are refused, because an estimate from them needs survey weights.
- `reproduce_code` and `check_answer` do not cover it. The address in the citation repeats the request once you add your key.

The key is never in a result, an error or a log. A web server refuses to start with one. `scripts/live_check_census_key.py` checks the tool with your key.

This product uses the Census Bureau Data API but is not endorsed or certified by the Census Bureau.

### Census economic indicators

`census_search_indicators` and `census_get_indicators` read the [file Census publishes for each program](https://www.census.gov/econ_datasets/), with no key.

| Program | What it has | Reach |
|---|---|---|
| `MARTS` | Advance retail and food services sales, by kind of store | From 1992, monthly |
| `MRTS` | The same a month later, with more kinds of store, and inventories | From 1992, monthly |
| `RESCONST` | Building permits, housing starts, homes under construction and completed, for the nation and four regions | From 1959, monthly |
| `VIP` | Construction spending, private and public, by type | From 2002, monthly |
| `HV` | Homeownership and vacancy rates, and the number of homes, for the nation and four regions | From 1956, quarterly |
| `RESSALES` | New single-family houses sold and for sale, months' supply, and their median and average price. The nation and four regions; prices and supply for the nation only | From 1963, monthly |
| `BFS` | Applications for a business tax number (EIN) and the businesses with employees that came of them. The nation, regions, states and Puerto Rico, or 20 sectors for the nation | From July 2004, monthly |

- A name such as `MARTS/44X72/SM/US/SA` holds Census's codes for the program, category, type of figure and place. It ends in `SA` if the series is seasonally adjusted and in `NSA` if it is not, so the two are never mixed.
- Adjusted housing and construction figures are annual rates: the month's pace kept up for a year. The units say so.
- Census revises the newest months in each release, so the archive below keeps a copy of each file when its data change.
- The files ask whoever uses them to name the U.S. Census Bureau and the program, and not to change the precision of the values.
- Census revises building permits a few days after the monthly release, so the newest figure can differ from the press release.
- State homeownership rates are not in these files. For a state, the plan uses the American Community Survey.

New home sales:

- They are contracts signed, or deposits taken, for new houses built for sale. Census does not subtract the ones cancelled later.
- Existing homes are not covered. Their sales are published by the National Association of Realtors, and `plan_query` says so.
- The sample is small, so the result computes the 90 percent interval of the newest figure from Census's relative standard error. The margin of a monthly change is in the release and not in the file.
- Census revises each month in the next three releases, total sales by 6.7 percent on average. The release for January 2027 starts a new sample, and Census expects no break in the series.
- Prices by region, sales by price range and by type of financing are not in the file.

Business applications:

- An application for an EIN is not a business that opened. High-propensity applications are the part more likely to lead to a business with employees.
- The adjusted figures are the month's own count, not an annual rate. The total of the nation leaves out Puerto Rico.
- A formation is dated in the month of the application. Census has counted the older ones, and the newest are projections. The result gives the month.
- Counties, the weekly figures, a ranking of the states, and business closures are not covered.

## New York Fed rates

The rates come from the [Markets Data API](https://markets.newyorkfed.org/static/docs/markets-api.html), which needs no key. The federal funds rate starts in July 2000, the overnight bank funding rate in March 2016, SOFR and the other repo rates in April 2018, and the SOFR averages and index in March 2020. The New York Fed only revises a rate on the day it publishes it, so the archive below does not keep them.

Its [Terms of Use](https://www.newyorkfed.org/privacy/termsofuse) allow redistribution with a notice and a copyright line. Every result carries both; keep them if you publish the data.

UnitedStats is not affiliated with the New York Fed. The New York Fed does not sanction, endorse, or recommend any products or services offered by UnitedStats.

SOFR and BGCR are calculated with data licensed to the New York Fed by DTCC Solutions LLC. DTCC Solutions, its affiliates and the third parties it obtained data from have no liability for the content of this material.

## Household debt

The figures are those of the New York Fed's [Quarterly Report on Household Debt and Credit](https://www.newyorkfed.org/microeconomics/hhdc). Each quarter has its own data file, so the server finds the newest one on that page. Results are cached for six hours.

| Data | From |
|---|---|
| Balances of mortgages, home equity lines, auto loans, credit cards, student loans and other debt | 2003, quarterly |
| Share of each balance 90 or more days late, and what became 30 or 90 days late in the last four quarters | 2003, quarterly. New late payments on student loans, 2004 |
| Debt per person and late payments in Arizona, California, Florida, Illinois, Michigan, Nevada, New Jersey, New York, Ohio, Pennsylvania and Texas | 2003, quarterly |

- The source is a sample of Equifax credit reports. It leaves out people without a credit report, and the report gives no margin of error. The dollars are not adjusted for inflation.
- Lenders did not report missed payments on federal student loans from the second quarter of 2020 to the fourth of 2024. They appear from the first quarter of 2025, so delinquency jumps there because of the reporting. The results say so when their quarters include that time.
- Consumer credit (G.19) of the Federal Reserve Board comes from other sources and leaves out mortgages. The two do not add up, and a change must not mix them.
- The file has two figures for the share of all loans 90 or more days late, on different sheets. They are usually close, but for the third quarter of 2026 one is 3.26 percent and the other 3.43. `total` is the one from the balance by delinquency status, which agrees with the rates of each kind of loan, and the result gives both when they differ.
- Not covered: the other states, figures by age, new loans, credit scores and limits, foreclosures, bankruptcies, collections, and the years 1999 to 2002, which are in another file.
- A quarter's file stays at its address after the next one comes out, so the archive below does not keep copies.

The [Terms of Use](https://www.newyorkfed.org/privacy/termsofuse) allow redistribution and ask for this source: New York Fed Consumer Credit Panel / Equifax. Every result carries it. Equifax is a registered trademark of Equifax Inc.

## Treasury data

The Treasury tools read the [Fiscal Data](https://fiscaldata.treasury.gov/) API, which needs no key and may be reused freely. Results are cached for one hour.

| Data | From |
|---|---|
| Debt by day | April 1993. The part held by the public, for every business day since April 2005 |
| Debt by fiscal year | 1789 |
| Receipts, outlays and deficit | October 2013 |
| Receipts by source and outlays by function | March 2015 |
| Average interest rates | January 2001 |
| Interest expense | May 2010 |

Each Monthly Treasury Statement revises earlier months. The tools use the newest statement that prints a period; `treasury_get_budget` also takes an older `statement`, so the archive below does not need copies.

## Federal awards

The tools read the [USAspending.gov API](https://api.usaspending.gov/docs/endpoints), which needs no key. Results are cached for six hours.

- Awards start in fiscal 2008. The API's search does not take earlier dates.
- Amounts are obligations: what agencies committed to pay, less what they cancelled. They are not outlays and do not match the federal budget.
- A place can be where the money is used or where the recipient is. In fiscal 2025 that was $125 million against $67 million for Ecuador (read on 2026-12-24).
- Medicare is recorded in a few states, such as Minnesota and North Dakota, so state totals are not what residents receive.
- Agencies are whole departments. The tools refuse a part of one, such as NIH, and say which department holds it.
- Defense contracts appear 90 days late.
- Flood insurance adds up to $1.3 trillion a year to "other" awards in fiscal 2009 to 2013.
- The tools give totals only. They do not name recipients.
- USAspending.gov keeps correcting past years, and the archive below does not keep its earlier figures.

The names of agencies, states and countries are in `unitedstats/usaspending/places.py`. The "Live USAspending check" workflow says when they change.

## FHFA house prices

The tools read the [master file](https://www.fhfa.gov/data/hpi/datasets) of the FHFA House Price Index®, which needs no key. FHFA replaces it once a month. Results are cached for six hours, or until the hour at which FHFA publishes.

| Index | Places | From | Seasonally adjusted |
|---|---|---|---|
| Purchase-only | US and census divisions (monthly and quarterly), states, the 100 largest metros, Puerto Rico | 1991 | Yes |
| All-transactions | US, census divisions, states, about 400 metros, Puerto Rico | 1975, later for many metros | No |
| Expanded-data | US, census divisions, states, about 400 metros | 1991 | Yes |

The index has no prices in dollars. FHFA's distress-free, nonmetropolitan, manufactured home, county, ZIP code and tract indexes are not covered.

This product uses FHFA data but is neither endorsed nor certified by FHFA.

## FDIC bank data

The tools read the [BankFind Suite API](https://api.fdic.gov/banks/docs/), which needs no key. The data are in the [public domain](https://archive.fdic.gov/Content%20and%20Copyright), and FDIC asks to be acknowledged. Amounts are in thousands of dollars, as FDIC publishes them. Results are cached for six hours.

| Data | From |
|---|---|
| Each bank by quarter, and all insured institutions by quarter | 1984 |
| Commercial banks by year, with branches | 1934 |
| Failures | 1934. Losses by year since 1986 |
| Deposits by branch, each June 30 | 1994 |

- Quarterly totals leave out the insured branches of foreign banks, as FDIC's Quarterly Banking Profile does.
- FDIC corrects past reports and the API has only the newest version. The archive below does not keep them.
- Credit unions are not in these data. They have [their own tools](#credit-unions).

## Credit unions

The `ncua_` tools read the [quarterly Call Report files](https://ncua.gov/analysis/credit-union-corporate-call-report-data/quarterly-data) of the National Credit Union Administration (NCUA), which need no key. NCUA lists them as a [U.S. government work](https://ncua.gov/data.json). The tools cover every quarter since 2008. NCUA publishes each one about two and a half months after it ends. Amounts are in dollars.

- The totals are those of federally insured credit unions, as in NCUA's [Quarterly Credit Union Data Summary](https://ncua.gov/files/publications/analysis/quarterly-data-summary-2026-Q3.pdf). The search also finds the others: 85 in the third quarter of 2026, all with a state charter.
- Net income adds up from January 1. The totals also give it at an annual rate, as NCUA's summaries do.
- NCUA does not update a file after it comes out, while its later summaries revise past quarters. For example, members in the third quarter of 2025 are 145.0 million in the file and 144.7 million in the summary published a year later.
- Up to the first quarter of 2022 a credit union counts in the state of its address, and since then in the state NCUA records for its charter. With this rule the files give the same state figures as NCUA's Quarterly U.S. Map Review.
- Loans to other credit unions are part of loans since the first quarter of 2022.
- Each quarter is a file of about 8 MB, so a call reads at most 20. Results are cached for a day.
- Corporate credit unions, branches, failures, delinquency and capital ratios are not covered. `reproduce_code` writes the totals, not the search.

## Election campaign money

The `fec_` tools read three [bulk files](https://www.fec.gov/data/browse-data/?tab=bulk-data) of the Federal Election Commission (FEC), which need no key: totals of candidates since 1979, totals of PACs and party committees since 1995, and the links between committees and candidates since 1999. FEC writes them again every night, and each result names the day of its file.

- Only totals. None of these files has donors, treasurers or addresses, and the tools never download the ones that do. Filers that are not committees are dropped when reading, because some are one person. [Federal law](https://www.fec.gov/updates/sale-or-use-contributor-information/) forbids using contributors' names and addresses to ask for money or for business.
- Each figure covers two years, such as 2023-2024. A campaign for president lasts up to four and one for the Senate six. Figures run up to the last report, whose day comes with each one, and change when a report is amended.
- When a campaign committee becomes a PAC, the FEC moves its money of those two years to the PACs, and the candidate's row loses it. `linked_pacs` has the PACs that the FEC links to the candidates, and `pac_before` says whether each was already a PAC in the two years before. The files do not say when a committee changed.
- Transfers between committees can count the same money twice, as the FEC [explains](https://www.fec.gov/campaign-finance-data/all-candidates-file-description/).
- What super PACs spend for or against a candidate is not in that candidate's figures.
- The FEC publishes what is filed without correcting it. `adds_up` is false where the cash at the start, plus the money raised, minus the money spent, is over 5 percent away from the cash left.
- A race has the people whose election is in those two years. For president it is the next election.
- The FEC's [robots.txt](https://www.fec.gov/robots.txt) asks for ten seconds between requests, so the first call can take 40 seconds. Results are cached for 12 hours.
- Not covered: donors, single contributions, outside spending by candidate, totals of a whole party or election, and state and local elections.

The FEC forbids [commercial use](https://github.com/fecgov/FEC/blob/master/ACCEPTABLE-USE-POLICY.md) of this information, which for it includes training AI models. It does not endorse this product.

> [!WARNING]
> **Do not train AI models with these figures.** LIDE does not. Many AI apps, above all on free plans, may train on your chats: before you ask about campaign money, turn that off in the app's settings, or use an app or plan that does not do it.

## Home loans (HMDA)

`hmda_get_home_loans` reads the [HMDA Data Browser API](https://ffiec.cfpb.gov/documentation/api/data-browser/) of the Federal Financial Institutions Examination Council and the Consumer Financial Protection Bureau (CFPB). Lenders file these reports under the Home Mortgage Disclosure Act. The API needs no key. The data are in the [public domain](https://www.consumerfinance.gov/privacy/website-privacy-policy/), and the CFPB asks to be cited. Results are cached for six hours.

- Years start in 2018. Each comes out in June of the next one. Lenders can correct a year for three years, so the newest three are not final, and results say so.
- The denial rate is denied / (originated + approved but not accepted + denied), the definition in the [CFPB's reports](https://files.consumerfinance.gov/f/documents/cfpb_2023-mortgage-market-activity-and-trends_2024-12.pdf). It leaves out withdrawn and incomplete applications.
- Counts cover all home loans: second mortgages, home equity lines, rentals and apartment buildings too. The CFPB's reports often use a narrower group, so their denial rates differ: 9.4 percent for home purchases in 2023, and 15.0 here.
- The smallest lenders do not report. The number of loans that makes a lender report rose in 2020 and fell for 2023, which is part of the change between years.
- A gap between groups does not account for income, debt or credit score.
- One call splits the figures by one thing: loan purpose, loan type, race, ethnicity or sex. The API cannot cross two of them, such as race and purpose.
- The API is asked once per place and year, so a call takes up to 52 of them: every state for one year, or a few places over time.
- A metro area is given by its code, which `fhfa_search_places` finds. The largest are split into divisions. Connecticut has counties up to 2023 only.
- Not covered: interest rates, reasons for denial, single lenders, census tracts, income, loan amounts of denied applications (some reports have absurd ones) and years before 2018.

## Federal Reserve Board releases

`frb_search_series` and `frb_get_series` read the XML file the Board publishes with each release, with no key. The Board is retiring its [Data Download Program](https://www.federalreserve.gov/feeds/g19.html) on July 1, 2027 and names these files as a replacement, so UnitedStats does not use that program.

| Release | Data | Published |
|---|---|---|
| [G.17](https://www.federalreserve.gov/releases/g17/current/) | Industrial production, capacity utilization and vehicle assemblies | Monthly |
| [G.19](https://www.federalreserve.gov/releases/g19/current/) | Consumer credit, and rates on credit cards and loans | Monthly |
| [H.15](https://www.federalreserve.gov/releases/h15/) | Treasury yields, Treasury bills, prime rate, discount rate, federal funds and commercial paper. The 10-year yield starts in 1953 by month and in 1962 by day | Each business day |
| [H.6](https://www.federalreserve.gov/releases/h6/current/default.htm) | Money stock (M1 and M2), their parts, and the monetary base, adjusted for season or not. Monthly averages, from 1959 | Monthly |
| [H.10](https://www.federalreserve.gov/releases/h10/current/) | Exchange rates of 23 currencies, from 1971, and the nominal dollar indexes, from 2006. By day, month and year | Weekly |

- The first call for G.17 downloads about 9 MB, and for H.15 about 4 MB. Results are cached for six hours, or until the release is due.
- Series the Board stopped are left out: electric power use in G.17, and the H.15 rates that ended by 2016. Some of those, such as mortgage rates and Moody's bond yields, belong to other companies.
- The archive below does not keep H.15, because market rates are not revised. It does not keep H.10 either, although its dollar indexes are revised.
- M1 counts savings deposits since May 2020, so it cannot be compared across that month. M2 can.
- Exchange rates are noon buying rates in New York, not a rate anyone is offered. The euro, the pound and the Australian and New Zealand dollars are in U.S. dollars per unit; all others are units per U.S. dollar. A holiday has no rate and is left out.
- Not covered: the weekly money stock, M3 (which the Board stopped), and exchange rates or dollar indexes adjusted for inflation.

`frb_get_wealth_distribution` reads the [Distributional Financial Accounts](https://www.federalreserve.gov/releases/z1/dataviz/dfa/index.html), by quarter from the third of 1989.

- They are estimates: the Board splits the totals of its Financial Accounts with the Survey of Consumer Finances, taken every three years. Each new survey revises past quarters, and there is no margin of error.
- Dollars are of the time, not adjusted for inflation. A group's average is not what a typical household has.
- The top 1%, the top 10% and all households are added up from the Board's groups, and marked `combined`.
- Not covered: the median household, which is in the Survey of Consumer Finances, wealth by state, and the finest components of the detail files.
- The Board's information is in the [public domain](https://www.federalreserve.gov/disclaimer.htm) and it asks to be cited as the source.

## Energy

`eia_get_energy` reads the open files of the Energy Information Administration (EIA). They need no key, and EIA lets programs [read them](https://www.eia.gov/robots.txt).

| Measure | Reach | Units | File |
|---|---|---|---|
| Electricity prices and sales, by kind of customer | Nation and states, by month or year from 1990 | Cents per kilowatthour, million kilowatthours | [State electricity data](https://www.eia.gov/electricity/data/state/) |
| Net generation of electricity, by fuel | Nation and states, by year from 1990 or by month from 2001 | Thousand megawatthours | The same page |
| Regular gasoline | Nation, regions, nine states and ten cities, by week, month or year | Dollars per gallon | [Petroleum tables](https://www.eia.gov/dnav/pet/pet_pri_gnd_dcus_nus_w.htm) |
| Diesel | Nation, regions and California, by week, month or year | Dollars per gallon | The same |
| Crude oil: WTI and Brent | Spot prices by day, week, month or year | Dollars per barrel | [Spot prices](https://www.eia.gov/dnav/pet/pet_pri_spt_s1_d.htm) |
| Crude oil production | Nation, producing states and the Gulf, by month or year | Thousand barrels per day | [Production](https://www.eia.gov/dnav/pet/pet_crd_crpdn_adc_mbblpd_m.htm) |
| Crude oil stocks | Nation, by week | Thousand barrels | [Weekly stocks](https://www.eia.gov/dnav/pet/pet_stoc_wstk_dcu_nus_w.htm) |
| Natural gas prices, by kind of customer | Nation and states, by month or year | Dollars per thousand cubic feet | [Prices by state](https://www.eia.gov/dnav/ng/ng_pri_sum_a_epg0_prs_dmcf_m.htm) |
| Natural gas at the Henry Hub | Spot prices by day, week, month or year | Dollars per million Btu | [Henry Hub](https://www.eia.gov/dnav/ng/ng_pri_fut_s1_d.htm) |
| Natural gas in storage | 48 states and five regions, by week | Billion cubic feet | [Weekly storage](https://www.eia.gov/dnav/ng/ng_stor_wkly_s1_w.htm) |
| Carbon dioxide from energy, total, by fuel or sector, and per person | Nation and states, by year from 1960 | Million metric tons, metric tons | [State emissions](https://www.eia.gov/environment/emissions/state/) |

- The price of electricity is the revenue of utilities divided by their sales. It is not the rate of a plan. EIA writes 0 where a group had no customers, and the tool shows it as missing.
- Until 2002 EIA had a kind of electricity customer called Other, and none for transportation. The tool leaves Other out and says so for those years.
- Net generation is what a place makes, not what it uses. The total leaves out small-scale solar, such as panels on roofs.
- Monthly electricity figures of the newest year are preliminary, and `preliminary_from` says from which month. The months of 2011 to 2022 do not add up to EIA's figure for the year in some states, so ask for annual figures for a year.
- Each result gives the day of EIA's file in `edition`. Files are kept for an hour. Generation by month comes from a file of 20 MB, with at most ten years in one call.
- `bts_get_transport` has the national monthly price of gasoline and diesel too. For how much energy prices rose for consumers, use the Consumer Price Index.
- Not covered: Census divisions, quarters, small-scale solar, forecasts, coal, imports and exports, hourly electricity, single power plants, and greenhouse gases other than carbon dioxide. A person can find most of them in [EIA's data browser](https://www.eia.gov/opendata/browser).

EIA's data are in the [public domain](https://www.eia.gov/about/copyrights_reuse.php), and it asks to be named with the date.

## Checking an answer

`check_answer` takes the user's question and each figure of a draft answer, with its period and its series. It reads the figures from the agency again and returns the wrong ones with a fix. A figure it cannot read comes back as not checked, never as confirmed. So does one that the question wants as first published, because the check reads only current figures, unless its `source` is `phillyfed`. For each confirmed figure it names the series and says what it could not compare.

| `source` | `series_id` |
|---|---|
| `bls` | The BLS ID: `LNS14000000`, or `ENU4820110010` for the jobs of Harris County, Texas |
| `census` | `acs1/B19013_001/Texas`, `acs5/B19013_001/Texas`, `trade/balance/Ecuador`, `product/imports/00120/Ecuador`, `duty/average_duty_rate/Ecuador`, `population/births/Texas`, `saipe/poverty_rate/Harris County, Texas`, `report/1/Median income/All households`, `indicator/MARTS/44X72/SM/US/SA` |
| `nyfed` | `SOFR`, `EFFR/target_high`, `hhdc/balance/mortgage`, `hhdc-state/debt_per_person/Texas` |
| `treasury` | `debt/total`, `budget/deficit`, `breakdown/outlays/Net Interest`, `rates/Treasury Bills`, `interest/total` |
| `fhfa` | `purchase-only/TX`, or `purchase-only-nsa/TX` if not seasonally adjusted |
| `frb` | The series name: `IP.B50001.S`, `RIFLGFCY10_N.B`, `M2.M`, `RXI_N.B.JA`; `wealth/net_worth/share/Top 1%` |
| `dhs` | `permanent_residents/Ecuador`, `naturalizations/Ecuador`, `green-card-class/Refugees and asylees/Ecuador`, `encounters/southwest/Ecuador`, `refugee_arrivals/Syria`, `asylum_grants/Venezuela`, `removals/Mexico` |
| `cms` | `medicare/beneficiaries/Texas`, `medicare/medicare_advantage/Harris County, Texas`, `medicaid-updated/total/Texas`, `medicaid-preliminary/children/Texas` |
| `cdc` | `deaths/Texas`, `births/Texas`, `death-rate/Suicide`, `birth-rate/Teen Birth Rates/15-19 years`, `infant-mortality/Infant mortality`, `state-death-rate/Suicide/Texas`, `final-deaths/Cancer/Texas`, `life-expectancy/Texas/Female`, `health/obesity/Texas`, `county-health/obesity/Harris County, Texas` (`health-age-adjusted` and `county-health-age-adjusted` for those rates) |
| `fema` | `total_assistance/Texas` and `declarations/Texas/Hurricane`, by the year of the declaration; `disaster/4827/public_assistance` |
| `fdic` | `industry/net_income/United States`, `bank/628/assets`, `commercial/branches/Texas`, `failures/count/United States`, `deposits/Miami-Dade, Florida` |
| `fec` | `S6OH00163/raised` for a candidate and `C00010603/spent` for a committee, by FEC's number and two years: `2023-2024` |
| `ncua` | `credit_unions/United States`, `assets/Texas`, `members/5536` for the credit union with that charter number |
| `irs` | `income/wages/amount/Texas`, `migration/net_people/Texas`, `migration/net_people/Texas/California` |
| `phillyfed` | `payrolls/2026-11`, payroll jobs as the report published in that month gave them; `gdp-growth/2026-11`, GDP growth as it stood in the middle of that month |
| `fna` | `snap/persons/Texas`, `snap/benefits/United States`, `snap-costs/total_costs` |
| `whd` | `state/Texas` for the rate in force, `state/New York/remainder` where a state has several, `history/Texas` by year, `federal`, `tipped/Texas` |
| `bts` | `traffic_deaths`, `gasoline_price` and the other series of the tool; `air_passengers-adjusted` if seasonally adjusted |
| `eia` | `electricity_price/residential/Texas`, `electricity_generation/coal/United States`, `gasoline_price/Florida`: a measure, its category if it has them, and a place |
| `usdm` | `area_percent/D1/Texas` for D1 or worse, `area_percent/D1-only/Texas` for D1 alone, `people/D1/US`, by the date of the map |
| `hmda` | `originated/Texas`, `denial_rate/United States`, `denial_rate/race/Asian/Texas` |
| `epa` | `aqi/days_over_100/Houston, TX`, `aqi/median_aqi/Harris County, Texas` |
| `nces` | `scores/reading/4/average_score/Texas`; `change/reading/4/average_score/2019/Texas`, the change from 2019 to the year in `period`; `graduation/all_students/Texas`, with `2021-2022` as the period of the school year 2021-22 |
| `bjs` | `redesigned/rate/Robbery` for the report for 2025, `victimization/rate/Robbery` for those up to 2024, `violent-crime/all`, `victimization-by/age/Total violent crime/18-24` |
| `scorecard` | `graduation_rate/204796`, a measure and the college's ID |
| `fbi` | `yearly/homicide/US`, `yearly_rate/burglary/Texas`, `city/robbery/Chicago, Illinois` or `city_rate/...`, by year. With your own key: `offenses/homicide/US`, `rate/burglary/Texas`, `clearances/robbery/RI0040900`, `share_solved/homicide/US`, by month |
| `dol` | `initial_claims/United States`, or `initial_claims-nsa/United States` if not seasonally adjusted; `insured_unemployment/Texas`, `insured_unemployment_rate/Texas`; by the Saturday the week ends on |
| `usaspending` | `total/all`, `contracts/agency/NASA`, `total/country/Ecuador`, `grants/recipient-state/Texas` |

It also checks the change in a figure from the period before or from a year earlier. It does not check rankings, or shares and sums that no tool gives.

For the result of a `calc_` tool, `calculation` takes the place of `source` and `series_id`: it holds the tool's name and arguments. `check_answer` runs the calculation again and compares the figure, its unit and its margin of error. It also says when the answer gives the published figure in place of the calculated one. It does not look for newer periods of a calculation.

## Calculations

The `calc_` tools read their inputs from the agencies again, so no number is copied by hand. Each result has the formula and a citation for every input. `calc_difference_test` and `calc_change` are the exceptions: they take the numbers you give them, so the citations are those of the figures.

| Tool | Formula | Limits |
|---|---|---|
| `calc_change` | Last - first; 100 × (last - first) / first; and 100 × ((last / first)^(1 / years) - 1) for average annual growth | Up to 60 figures in one unit, for the same two periods. A percent or a share changes in percentage points. No percent change from zero or a negative number |
| `calc_acs_total` | The Census Bureau's, from [chapter 8 of its ACS handbook](https://www.census.gov/content/dam/Census/library/publications/2018/acs/acs_general_handbook_2018_ch08.pdf). Of several estimates of zero, only the largest margin counts | Refuses medians and averages, places of different levels, and a line together with its own parts |
| `calc_real_values` | Figure × index of the chosen period / index of its own period, with the CPI-U or the chained C-CPI-U | Dollar figures, house price indexes and employment cost indexes only |
| `calc_per_person` | Total / population on July 1 of the same year | From 2020. Refuses averages, rates and indexes |

- An amount for a year uses the average index of its months. An amount on a date, such as the debt, uses the index of that month.
- A monthly figure adjusted for season uses the adjusted CPI-U, as BLS does in [Real Earnings](https://www.bls.gov/news.release/realer.tn.htm). The others use the one not adjusted.
- BLS has no index for October 2025. Averages leave it out, [as BLS's own do](https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm), and a figure for that month alone cannot be adjusted.
- Series are written as in the table of `check_answer` above.
- `calc_change` warns when the periods are at different times of the year and the figures are not seasonally adjusted, when dollars include inflation, and when a change is within its margin of error, with the test of `calc_difference_test`. Between months or quarters less than a year apart, its growth per year is an annual rate, and it says so. `check_answer` does not run it again: pass it the two figures.
- `reproduce_code` writes scripts that read every input again and repeat the calculation. For `calc_real_values` and `calc_per_person` it covers BLS, Census (`acs1`, `acs5`, `trade`, `population`), Treasury (`debt`, `budget`, `interest`), FHFA and USAspending. The scripts need the periods of the result, not `latest`, and an amount per person also needs its `population_vintage`, passed as `vintage`.

## Immigration data

The DHS tools read published pages and files and need no key.

| Data | Source | Reach |
|---|---|---|
| Green cards and naturalizations by country of birth | [Yearbook of Immigration Statistics](https://ohss.dhs.gov/topics/immigration/yearbook/2024) | Fiscal 2015 to 2024 |
| Green cards by class of admission | Same | Fiscal 2024 |
| Border encounters by citizenship | [CBP Nationwide Encounters](https://www.cbp.gov/document/stats/nationwide-encounters) | From fiscal 2021, by month. CBP names 21 citizenships and groups the rest |
| Refugee arrivals | Yearbook, 2024 edition | Totals from fiscal 1980, nationalities 2015 to 2024 |
| People granted asylum, affirmatively and defensively | Yearbook, 2024 edition | Totals from fiscal 1990, nationalities 2015 to 2024 |
| Removals, returns and Title 42 expulsions | [Yearbook, 2023 edition](https://ohss.dhs.gov/topics/immigration/yearbook/2023), the last with these tables | Totals from fiscal 1892, nationalities 2014 to 2023 |
| The same by month, and for years after 2023, preliminary | [Key metrics on repatriations](https://ohss.dhs.gov/khsm/dhs-repatriations) | October 2009 to November 2024, with every nationality |

- DHS rounds the yearbook figures to the nearest 10.
- CBP's file for fiscal 2020 is in a folder that its [robots.txt](https://www.cbp.gov/robots.txt) closes to programs, so UnitedStats does not read it.
- Each figure of refugees, asylum, removals and returns comes with DHS's definition. "Deportation" is not a category there: it usually means removals, which are based on an order. Returns are not.
- Removals and returns count events, not people. Counts that ICE and CBP publish differ from them.
- Administrative returns include withdrawals at ports of entry only in fiscal 2018 to 2023, so those years do not compare with the others.
- The key metrics and the yearbook were counted at different dates. For fiscal 2023 the first have 177,540 removals and the second 183,360. The tools use the yearbook for the years it has.
- The newest key metrics, read in December 2026, end in November 2024. DHS says that its [monthly tables](https://ohss.dhs.gov/topics/immigration/immigration-enforcement/monthly-tables), which have the same totals, are delayed while under review.
- Not covered: asylum applications and pending cases, removals by criminal record, ICE arrests and detention, visas, and the unauthorized population, which DHS estimates in reports without a table to read.

When DHS publishes a new yearbook, update `EDITION` and the table numbers in `unitedstats/dhs/constants.py`. DHS renumbers its tables, so check each one. Those of refugees, asylum, removals and returns are in `unitedstats/dhs/flow_tables.py`, with `PROTECTION_EDITION` and `REMOVALS_EDITION`.

UnitedStats is not affiliated with or endorsed by DHS or CBP.

## FEMA disasters

The tools join two [OpenFEMA](https://www.fema.gov/about/openfema) datasets, which need no key: Disaster Declarations and Disaster Summaries, both `FEMA Web`, version 1. Results are cached for six hours.

| Data | Complete from |
|---|---|
| Major disasters and emergencies declared, by state and type of incident | 1953 |
| Public Assistance and Hazard Mitigation, obligated | 1999 |
| Individual Assistance, approved | 2003 |

- Amounts are totals to date for the disasters declared in each year, not what was spent in it.
- Flood insurance, SBA loans and the aid of other agencies are not covered, nor are figures by county.
- The [OpenFEMA terms](https://www.fema.gov/about/openfema/terms-conditions) bind whoever uses the API. They allow statistics and reporting, and ask users to indemnify FEMA and to destroy their copies if it requests so. The archive below therefore keeps none.

This product uses the Federal Emergency Management Agency's OpenFEMA API, but is not endorsed by FEMA. The Federal Government or FEMA cannot vouch for the data or analyses derived from these data after the data have been retrieved from the Agency's website(s).

## IRS tax return statistics

The tools read the files of the IRS's Statistics of Income, which need no key. The server finds the newest year by itself. Results are cached for six hours.

| File | Years | Latest published |
|---|---|---|
| [Historic Table 2](https://www.irs.gov/statistics/soi-tax-stats-historic-table-2): income and tax by state and size of income | Tax years 2014 to 2023 | August 2026 |
| [Migration data](https://www.irs.gov/statistics/soi-tax-stats-migration-data): moves between states | 2011-2012 to 2023-2024 | November 2026 |

- Both count tax returns. People who do not file are missing, and movers count only if they filed in both years.
- The migration counts from 2011-2012 to 2017-2018 jump in ways that real moves do not explain, and [a study](https://doi.org/10.1007/s11113-021-09663-6) advises against using them. Results with those years carry a warning.
- The IRS withholds flows between two states with fewer than 10 returns. The tools give those as null.
- Moves between counties, income by county or ZIP code, and earlier years are not covered.
- Each year has its own address, so the archive below does not keep these files.
- The IRS states no licence for the files. They are works of the U.S. government, with no copyright in the United States.

UnitedStats is not affiliated with or endorsed by the IRS, and does not give tax advice.

## USDA food and farm data

The `ers_` tools read files the [Economic Research Service](https://www.ers.usda.gov/data-products/) publishes, with no key. They are in the public domain, and [USDA asks to be credited](https://www.usda.gov/policies-and-links). Results are cached for six hours.

| Data | From | Updated |
|---|---|---|
| Food price changes and forecasts | 1974; forecasts for this year and next | Monthly |
| Forecasts made each month | 2003 | Monthly |
| Farm income, sales, costs, assets and debt | 1910 for the nation; for states, 1924 for sales and 1949 for income | February, September and December |
| Food insecurity | 2001 for the nation, 2006-2008 for states | Ended: 2024 is the last year |

- Food price forecasts dated before 2023 are what today's method would have given, not what ERS published then. Results say so.
- National farm figures after the last year with state figures are forecasts, and are marked.
- [USDA ended the food security report](https://www.fna.usda.gov/newsroom/usda-0219.25) in September 2025.
- The archive below does not keep these files. ERS keeps its own past farm releases and food price forecasts on its pages.
- Not covered: harvests and numbers of farms, which another USDA agency publishes.

## SNAP (food stamps)

The `fna_` tools read the [SNAP data tables](https://www.fna.usda.gov/pd/supplemental-nutrition-assistance-program-snap) of the Food and Nutrition Administration, formerly the Food and Nutrition Service (FNS). They need no key, are in the public domain, and USDA asks to be credited. Results are cached for six hours.

| Data | From | Updated |
|---|---|---|
| People, households and benefits, by month or fiscal year, for the nation, the states, the District of Columbia, Guam and the Virgin Islands | October 1988 | Monthly, about three months later |
| Benefits, other costs and total cost, for the nation | Fiscal 1969 | Yearly |

- A fiscal year's people are the average of its months. Its benefits are the total.
- The monthly file leaves out Pandemic EBT. Another table on the same page includes more, and has 48.2 million people for fiscal 2023, not 42.2 million.
- January and February 2019 are distorted by the government shutdown, and so is the average for fiscal 2019. Results say so.
- For fiscal 2020 to 2022 the monthly file has 0.3 to 0.8 percent more in benefits than USDA's annual summary. Results say so.
- Puerto Rico, American Samoa and the Northern Mariana Islands have a separate grant and are not in the file.
- USDA revises the newest months. The archive below does not keep these files, so an earlier version of a figure is not available.

## Weekly claims for unemployment insurance

`dol_get_weekly_claims` reads two files of the Department of Labor (DOL). They need no key. The figures are in the [public domain](https://www.dol.gov/general/aboutdol/copyright), and DOL asks to be credited. Results are cached for six hours, or until the next release is due.

| Data | File | From | Seasonal adjustment |
|---|---|---|---|
| Initial claims, insured unemployment (continuing claims), their 4-week averages and the insured unemployment rate, for the nation | [Weekly news release](https://www.dol.gov/ui/data.pdf), a PDF | The last year, about 53 weeks | Adjusted, as the news reports them |
| Initial claims, insured unemployment and its rate for the states, the District of Columbia, Puerto Rico and the Virgin Islands | [Report ETA 539](https://oui.doleta.gov/unemploy/csv/ar539.csv), and the release for the newest week | February 1986 | None: DOL adjusts only the nation |

- The newest week is an advance figure, which the next release revises. Insured unemployment comes out a week after initial claims. Results give the date of the release and mark the advance figures.
- There are no older national weeks. The tool says so, and warns against building them from the states.
- The release also has a few national weeks without seasonal adjustment. They are in a list of their own.
- The numbers in the PDF are compared with each other before any is given: dates, changes from week to week, averages, the summary table, the first paragraph, and the sum of the states. If one does not agree, the tool gives an error and no figure. If only the table of the states cannot be read, as in the release of January 8, 2026, states come from their own reports, with a warning.
- The states do not add up to the national headline, which is adjusted for season. The advance week also counts claims by the state that pays them, and earlier weeks by the state where the person lives. For the week ending December 12, 2026 the reports of the states add up to 207,261 claims. DOL's 208,440 also has its estimate of 1,179 for Mississippi, whose report is missing.
- State figures add the workshare equivalents to the claims (columns c3 and c7, and c8 and c12), as DOL's release does. The rate is insured unemployment over covered jobs (c18). Column c19 is an average of 13 weeks, not the rate of the week.
- A zero in the files stands for a report that did not arrive. The tool gives it as missing and names the state. A report can also arrive incomplete: Puerto Rico has 377 weeks claimed for August 22, 2026, and about 17,000 two weeks later.
- The insured unemployment rate is not the unemployment rate, which is from BLS. The special programs of the pandemic are not in these figures.
- `reproduce_code` has scripts for the states. There is none for the nation, whose PDF needs all the checks above.
- `check_answer` compares a week with the same week a year earlier, 364 days before.
- The archive below does not keep these files.
- Not covered: who gets the insurance, for how long, and how much it pays.

UnitedStats is not affiliated with or endorsed by the U.S. Department of Labor.
## Minimum wage

The `whd_` tools read five web pages of the [Wage and Hour Division](https://www.dol.gov/agencies/whd/minimum-wage) of the Department of Labor. They need no key and are [in the public domain](https://www.dol.gov/general/aboutdol/copyright). Results are cached for six hours. UnitedStats is not affiliated with or endorsed by the Department of Labor, and does not give legal advice.

| Page | Years | Updated, as read on January 1, 2027 |
|---|---|---|
| [State laws](https://www.dol.gov/agencies/whd/minimum-wage/state), compared with the [consolidated table](https://www.dol.gov/agencies/whd/mw-consolidated) | In force on January 1, 2027 | December 31, 2026 |
| [Tipped workers](https://www.dol.gov/agencies/whd/state/minimum-wage/tipped) | In force on January 1, 2027 | December 31, 2026 |
| [Changes by state](https://www.dol.gov/agencies/whd/state/minimum-wage/history) | 1968 to 2024, with gaps before 2000 | January 2025 |
| [Federal changes](https://www.dol.gov/agencies/whd/minimum-wage/history/chart) | Since October 24, 1938 | Not given; the last change is of July 24, 2009 |

- They cover the 50 states, the District of Columbia and five territories. The history leaves out American Samoa and the Northern Mariana Islands.
- Many states change their rate on January 1. The page can take weeks to follow, or have the new rates some days before: on December 31, 2026 it already had those of 2027, and no longer those of 2026. Every result gives the day the rates are for, as `effective_date`, and the date of the page. It says when that day is still to come, and when a usual day of change is near or has passed since.
- Where a state has no law or a lower rate, the federal minimum applies to most workers. Results give both.
- New York, Oregon and others have several rates, by region or size of employer. The history has only one for some of them: New York's leaves out New York City.
- The pages are read strictly: if a state is missing, a rate does not say which employers it is for or the layout changes, the tool fails and gives no wage. If the two pages of current rates disagree, the result says so.
- Three figures of the history are likely misprints, and results leave them out and say so: $12.00 for Florida and $5.15 for Georgia in 1981, and a federal $1.00 for some jobs in 1970.
- Amounts are in the dollars of their time. `calc_real_values` adjusts `federal` and `history/Texas` for inflation.
- Not covered: the minimum wages of cities and counties, except for the regions on the page of the states; the rates of 2025 and 2026; lower rates for young workers and students; overtime; and how many people earn the minimum, which BLS publishes.

## Transport

`bts_get_transport` reads two datasets of the Bureau of Transportation Statistics: [Monthly Transportation Statistics](https://data.bts.gov/d/crem-w557) and the one of its [Transportation Services Index](https://data.bts.gov/d/bw6n-ddqk). They need no key and are marked as public domain. Results are cached for six hours. BTS collects many of these figures from other agencies, and results name them.

| Data | Made by | From | Seasonally adjusted |
|---|---|---|---|
| Airline passengers: all, domestic, international | BTS | 2000 | Both |
| Vehicle miles on all roads | Federal Highway Administration | 2000 | Both |
| Transportation Services Index for freight and passengers | BTS | 2000 | Only adjusted |
| Flights on time | BTS | 2018 | No |
| Transit trips: all, rail, bus | Federal Transit Administration | 2002 | No |
| Traffic deaths by quarter | National Highway Traffic Safety Administration (NHTSA) | 2008 | No |
| Traffic deaths per 100 million vehicle miles by quarter | NHTSA | 2013 | No |
| Regular gasoline and on-highway diesel prices | Energy Information Administration | 1990 and 1994 | No |

- All figures are national.
- NHTSA's figures for the two newest years are projections, and BTS adds them late. In December 2026 it had no deaths for the second quarter of 2025, so there is no total for 2025. Results say so and link to [NHTSA's report](https://rosap.ntl.bts.gov/view/dot/94374), which has it.
- BTS listed April 2023 twice, with two numbers of deaths. The tool gives the one in NHTSA's report. For any other month listed twice with different values it gives none, and says so.
- Transit trips are 0.2 to 0.4 percent below the Federal Transit Administration's own file, which is revised first.
- If BTS stops updating a series, results say that its newest figure is not current.
- Not covered: traffic deaths by state or cause, single airports, airlines or transit systems, and other columns of the first dataset. Truck tonnage and rail carloads belong to private associations, some columns have no stated source, and others have missing months.

## School test scores

The `nces_` tools read the [NAEP Data Service](https://www.nationsreportcard.gov/api_documentation.aspx) of the National Center for Education Statistics (NCES). NAEP, the National Assessment of Educational Progress, is also called the Nation's Report Card. The service needs no key. The data are in the public domain, and NCES asks to be [cited](https://www.nationsreportcard.gov/faq.aspx) with the year and name of the assessment. NCES also asks not to keep results in databases, because they can change, so they are cached for six hours only.

| Data | Grades | From |
|---|---|---|
| Average score, and percent of students below Basic, at or above Basic, at or above Proficient, and at Advanced, for the nation | 4, 8 and 12 | 1990 for mathematics and 1992 for reading; 2005 for mathematics in grade 12 |
| The same for the states, the District of Columbia and the schools of the Department of Defense (DoDEA) | 4 and 8 | The 1990s, for those that took part; all since 2003 |
| The same for Puerto Rico, mathematics only | 4 and 8 | 2003 |

- NAEP tests samples of students, usually every two years. Each result has its standard error, and each change or difference has NCES's own test at the 5 percent level.
- NCES tests a change, or a state against the nation, on its own. When it sets one state against all the others it corrects for the number of pairs, which is stricter. `nces_compare_states` does the same.
- Each subject and grade has its own scale: 0 to 500, or 0 to 300 for mathematics in grade 12. Scores are not comparable between them.
- States are public schools only. `National public` is the figure to set them against. `United States` includes private schools.
- Until 1996 the tests gave no accommodations to students with disabilities or learning English. From 1996 to 2000 some years have both versions. Rows say which one they are.
- NCES prints whole numbers, rounded from more decimals than it shows. `published_as` has that number.
- A place that did not take part, a figure below NCES's reporting standards and one that rounds to zero are each marked as such, never given as zero.
- Not covered: other subjects, student groups such as sex, race or income, school districts, percentiles, the long-term trend tests, and states in grade 12. School enrollment is not covered either.

## High school graduation rates

`nces_get_graduation_rates` and `nces_compare_graduation_rates` read table 219.46 of the [Digest of Education Statistics](https://nces.ed.gov/programs/digest/), from NCES, with no key. The Digest is in the [public domain](https://nces.ed.gov/pubs2021/2021009.pdf) unless it says otherwise, and the Institute of Education Sciences asks to be [cited](https://nces.ed.gov/help/copyright.asp). The tools look for the newest edition on the Digest's [list of current tables](https://nces.ed.gov/programs/digest/current_tables.asp), at most once a day.

| Data | School years in the 2023 edition, the newest on December 25, 2026 |
|---|---|
| All students: the nation, the states, the District of Columbia, Puerto Rico and the Bureau of Indian Education | 2011-12 to 2021-22 |
| Eight groups by race and ethnicity, students with disabilities, English learners, economically disadvantaged, homeless and in foster care | 2020-21 and 2021-22 |

- The figure is the adjusted cohort graduation rate: the percent of public school students who got a regular diploma within 4 years of starting 9th grade. It is not the averaged freshman graduation rate, the dropout rate, or the share of people who completed high school.
- States set their own requirements for a diploma and decide whom they count in each group. Since 2017-18 the rate also counts alternate diplomas for students with the most significant cognitive disabilities. Some states changed their requirements during the pandemic.
- To protect privacy, NCES rounds some rates to a whole number and gives others only as "at least 90 percent". Those come in `bound`, in words. A missing rate says whether it is not available or below the reporting standards. Neither is ever given as a number, and the comparison lists those states apart.
- NCES prints whole numbers. `published_as` has that number.
- The table's footnotes come with the figures they are about, such as the states whose data were imputed in the national rate, and NCES's warning about Alabama's rates up to 2013-14.
- In the 2023 edition, Maine and Hawaii have the same figures for both of the last two years in almost every group. The table does not say why, and results warn of it.
- Not covered: school districts and single schools, the number of graduates, rates after 5 or 6 years, dropout rates, and graduation from college.

## Colleges

The `scorecard_` tools read the [open file](https://collegescorecard.ed.gov/data/) of the College Scorecard, which the U.S. Department of Education publishes for each of some 6,300 colleges. It needs no key. The tools find the newest edition on that page once a day, and each result says its date.

They are for local use only. The site refuses some cloud machines, our public server among them, so a web server leaves these tools out and `plan_query` says that they work on a person's own computer.

| Measure | Whom it covers |
|---|---|
| Undergraduates, and the shares with Pell grants and federal loans | All undergraduates |
| Admission rate | Applicants. Colleges with open admission report none |
| Tuition and fees, in state and out of state | The published price, before aid |
| Cost of attendance and average net price | Full-time students in college for the first time who get federal aid. At public colleges the net price is only for those who pay in-state tuition |
| Graduation rate | Full-time students in college for the first time, within 150 percent of the normal time |
| Award rate within 8 years | All entering undergraduates, with part-time and transfer students |
| Median debt of graduates | Those who borrowed federal loans. Private and Parent PLUS loans are left out |
| Earnings 4 years after completing, and 10 years after entry | Those who got federal aid, work and are not studying |

- The newest figure of each measure is from a different year. Each one carries its year and its group of students, read from the department's [data dictionary](https://collegescorecard.ed.gov/files/CollegeScorecardDataDictionary.xlsx) at the time of the question.
- The department withholds figures that rest on few students. Results tell a withheld figure from one that the college did not report. Neither is a zero.
- Campuses of one university are separate colleges with their own costs and graduation rate, but debt and earnings are one figure for all of them. Results say so.
- When several colleges fit a name, `scorecard_search_colleges` lists them and says to ask you which one.
- The order of `scorecard_compare_state` is not a ranking of quality, and there is none for the whole country. It compares the colleges that mostly give the same kind of degree, leaves out graduation, debt and earnings figures of fewer than 30 students, and names the colleges without a figure.
- The department says that the current earnings 4 years after completing [include some graduate students by mistake](https://collegescorecard.ed.gov/files/GraduateStudentsEarningsErrata.pdf). Results for colleges with graduate degrees repeat it.
- Not covered: past years, fields of study, net price by income, loan repayment, the sex, race and age of students, SAT and ACT scores, national totals, and high schools. For tuition over the years, `plan_query` points to the [table](https://nces.ed.gov/programs/digest/d24/tables/dt24_330.10.asp) of the National Center for Education Statistics.

The department lists the data on [data.gov](https://catalog.data.gov/dataset/college-scorecard) under the Creative Commons Attribution licence, so results name the source. UnitedStats is not affiliated with or endorsed by the Department of Education.

## Medicare, Medicaid and CHIP enrollment

The `cms_` tools read two datasets of the [Centers for Medicare & Medicaid Services](https://www.cms.gov/), with no key. They are [works of the U.S. government](https://www.usa.gov/government-works), in the public domain. Results are cached for six hours.

| Data | From | Updated |
|---|---|---|
| [Medicare Monthly Enrollment](https://data.cms.gov/summary-statistics-on-beneficiary-enrollment/medicare-and-medicaid-reports/medicare-monthly-enrollment), for the nation, states and counties | 2013, by month and by year | Monthly |
| [State Medicaid and CHIP enrollment](https://data.medicaid.gov/dataset/6165f45b-ca93-5bb5-9d06-db29c692a360), for the 50 states and DC | June 2017 by month, and the average of July to September 2013 | Monthly |

- Never add Medicare to Medicaid. Over 12 million people are in both, and are counted in each. `dual_eligible` gives them.
- A year of Medicare is the average of its months. CMS hides counts of 1 to 10 people, and the tools give those as null.
- CMS publishes no national total of Medicaid in the file, so the tool adds up the 50 states and DC. When a state gave no figure, a warning names it.
- Each Medicaid month has a preliminary report and, a month later, an updated one, usually higher. The two are not comparable, so the tool marks each row and warns where they meet.
- Some states changed what they count, such as California in March 2026. Results that include the change say so.
- Census's survey, in `census_get_report_table` and `census_get_acs`, asks people about their coverage. Its figures differ from these counts.
- Not covered: spending, applications, eligibility decisions, renewals, enrollment by plan, the Marketplaces, Medicaid by county or in the territories, and enrollment by race, sex or age group.
- Both datasets keep one address as they are updated, and the archive below does not keep them.

UnitedStats is not affiliated with or endorsed by CMS.

## Crime

The `bjs_` tools read the tables of the [Bureau of Justice Statistics](https://bjs.ojp.gov/) (BJS) on the National Crime Victimization Survey, which asks households about the crimes they suffered. They need no key, are in the public domain, and the Department of Justice asks to be cited. Results are cached for six hours.

| Report | Years | Data |
|---|---|---|
| [Preliminary estimates for 2025](https://bjs.ojp.gov/library/publications/preliminary-victimization-estimates-ncvs-2025) | 2024 and 2025 | Number and rate by kind of crime |
| [Criminal Victimization](https://bjs.ojp.gov/library/publications/criminal-victimization-2024), 2021 to 2024 | The five years up to each, so 2017 to 2024 | Number and rate by kind of crime; for the last two years, the share reported to police and rates by group of victims |
| The same, for 2024 | 1993 to 2024 | Rate of violent crime, and of the part reported to police |

- The rates, the standard errors and the tests of each change are the ones BJS publishes. UnitedStats only multiplies the standard error by 1.96, as BJS does, for a margin of error at the 95 percent level. BJS tests each year against the last one of the report, and publishes no test between other years or between groups.
- The survey was redesigned, and the new questionnaire finds more crime: 28.7 violent victimizations per 1,000 persons in 2024, against 23.3 with the earlier one. BJS says the two are not comparable, so results never join them.
- The survey leaves out homicide, children under 12 and crimes against businesses, and counts crimes that nobody reported to police. The [FBI's figures](#crimes-known-to-police) count crimes known to police.
- BJS gives no figure for 2006.
- BJS also has an API with the answers of each household. It is not used: its `robots.txt` closes it to programs that fetch for the users of AI assistants.
- A new report is added by hand, because its tables can change. The live check fails when the final report for 2025, due in 2027, comes out.
- Not covered: hate crimes, identity theft, police and prisons.

### Crimes known to police

`fbi_get_yearly_crime` and `fbi_get_city_crime` read files that the FBI puts on its [downloads page](https://cde.ucr.cjis.gov/LATEST/webapp/#/pages/downloads). They need no key. Results are cached for six hours, and say which year's file they come from.

| File | Years | Used for |
|---|---|---|
| Estimated crimes, 1979 to 2025 | 1979 to 2025 | Every state, and the nation up to 2005 |
| Reported Crimes in the Nation, Table 1 | 2006 to 2025 | The nation, with the corrections the FBI has made since |
| Offenses known to law enforcement, Table 8 | 2022 to 2025, a file for each | Cities |

- The crimes are homicide, rape, robbery, aggravated assault, burglary, larceny and motor vehicle theft, and all violent and all property crime. UnitedStats computes the rates per 100,000 people from the FBI's count and population. All 180 that the FBI also publishes in Table 1 are equal.
- They count crimes that police learned of, homicide included. The `bjs_` survey also counts crimes that nobody reported, but only for the nation and without homicide. The CDC counts homicides from death certificates. The three do not match, and answers should name the one they use.
- The FBI corrects the file of the nation and that of the states at different times. In 2019 the states add up to 3.4 percent more violent crime than the nation.
- Its older reports and press releases can have other figures. It said in 2025 that violent crime fell 4.5 percent in 2024; its table now has a fall of 3.4 percent.
- The FBI says that its estimate for the nation in 2021 is not comparable with other years, because too few agencies reported while they changed systems.
- The definition of rape was widened in 2013. Rape and violent crime use the old one up to 2012 and the new one since.
- The FBI's notes on a state, such as limited data for Florida in 2025, come with its figures. Three things in the file are put right: a row of North Dakota with the letters of North Carolina, notes on New Hampshire that stand beside Nebraska, and a note on Florida and North Dakota that stands only beside one of them.
- A city's figures are what its own police reported, with nothing estimated. A city whose police did not send a full year is not in the table, and that is not zero crime.
- The FBI [advises against](https://ucr.fbi.gov/ucr-statistics-their-proper-use) ranking places by these figures, so no tool ranks them.
- Not covered: arrests, hate crimes, details of victims and offenders, police employees, and cities before 2022.

The FBI's information [may be distributed or copied](https://www.fbi.gov/privacy-policy). UnitedStats is not approved, endorsed or authorized by the FBI.

### Crimes reported to police, with your own key

This part is for what the files above lack: months, single police agencies and the share of crimes solved. The FBI's [Crime Data API](https://cde.ucr.cjis.gov/LATEST/webapp/#/pages/docApi) gives the crimes that police agencies report to it, to anyone with a free key from api.data.gov. The key belongs to one person, so the public server has none. If you run UnitedStats on your own computer:

1. Ask for a key at <https://api.data.gov/signup/>. It allows 1,000 requests an hour, shared by every agency that uses the service.
2. Set it as `DATA_GOV_API_KEY` in the settings of your AI program, and restart the server.

`fbi_get_reported_crime` then returns, for each month since January 2021 and for the nation, a state or one police agency:

- the offenses reported and the rate per 100,000 people, for violent crime, homicide, rape, robbery, aggravated assault, property crime, burglary, larceny, motor vehicle theft and arson;
- the clearances, which are offenses solved by an arrest or by exceptional means, and the share they are of the offenses;
- the population served by the agencies that reported, and the share it is of the place.

`fbi_search_agencies` finds the code of a police department or sheriff. What the [files above](#crimes-known-to-police) say of the figures also holds here. What to know besides:

- Agencies report late or not at all. Those that reported covered 74 to 80 percent of the nation in 2021, when they had to change to a new system, and 93 to 97 percent since. Months under 80 percent are marked, and the newest ones are left out unless you ask for them.
- There are no yearly totals: the files above have them. Added up, the months of the nation have 1.6 percent fewer violent crimes than the FBI's own figure for 2025, and 24 percent fewer for 2021. Those of Florida have 19 percent fewer than its estimate for 2025. In the city of Providence they have 548 for 2024, and the FBI's table 536.
- Some agencies send the whole year as one report, and the FBI counts it all in December. Florida has 29,959 violent crimes in December 2022, and about 2,800 in each other month, while the coverage reads 85 percent all year. UnitedStats marks such years, by comparing December with the other months. Before 2021 this happened in the nation as a whole, so those months are refused.
- `scripts/live_check_fbi.py` checks these tools too if you set your key. That part has not run in full yet: the national homicide figures, and the kinds of crime other than violent crime, were never read from the real API while this was written.

The key is never in a result, an error, a script or a log, and a web server refuses to start with one.

## NOAA climate

The tools read the monthly files of the [U.S. Climate Divisional Database](https://www.ncei.noaa.gov/metadata/geoportal/rest/metadata/item/gov.noaa.ncdc:C00005/html) (NClimDiv), which are in the public domain and need no key. NOAA replaces them once a month and revises the two newest years.

| Places | From | Normal |
|---|---|---|
| The 48 contiguous states together, each state, nine climate regions, counties and the District of Columbia | 1895 | 1901-2000 |
| Alaska and its boroughs | 1925 | 1925-2000 |
| Hawaii and its counties | 1991 | 1991-2020 |

- NOAA publishes the months. UnitedStats adds them up into seasons and years, and computes normals, departures and ranks. The live check compares them with NOAA's own report.
- A county file has 40 MB, so the first question about counties takes some seconds. Results are cached for six hours.
- County names come from Census's list for 2020, with the eight former counties of Connecticut, because NOAA uses those.
- Cities, stations, daily weather and snowfall are not covered. Drought has [its own tools](#us-drought-monitor).

## U.S. Drought Monitor

The tools read the [web service](https://droughtmonitor.unl.edu/DmData/DataDownload/WebServiceInfo.aspx) of the Drought Monitor, which needs no key. The map is made by a university center, the USDA, NOAA and NASA together. Its [terms](https://droughtmonitor.unl.edu/About/Permission.aspx) allow any use if the authors are credited in their own words, and every result carries those words. Keep them if you publish the data.

- There is one map a week since 4 January 2000. It is dated on a Tuesday, comes out that Thursday, and is not revised later.
- "In drought" means D1 or worse. D0 is abnormally dry, not in drought. The names of the values say which it is: `d1_or_worse` is D1 to D4 together, and `d1_only` is moderate drought alone.
- `US` is the 50 states, D.C. and Puerto Rico. `lower 48` is the contiguous states with D.C., which the news often reports. On 22 December 2026 they had 27.15% and 32.44% in drought.
- The worst week of each year is chosen by UnitedStats: the week with the largest share at D1 or worse.
- Numbers of people are the authors' rough estimates. They spread people evenly over each county and use the 2010 census.
- The authors do not recommend the map for local conditions, so results for counties say so.
- The severity index (DSCI), square miles, river basins, climate divisions, tribal areas, the map images and drought forecasts are not covered. Of the territories, only Puerto Rico has figures here.

## EPA air quality

The `epa_` tools read the [yearly files of the air quality index](https://aqs.epa.gov/aqsweb/airdata/download_files.html) (AQI) of the Environmental Protection Agency, which need no key and are in the public domain. They start in 1980 and have some 1,000 counties and 500 metro areas. EPA replaces them twice a year. Results are cached for a day.

- Each day's index is that of the highest monitor and pollutant of the place. It is not an average of what residents breathe.
- Places without monitors are absent. That does not mean that their air is clean.
- The days with data differ between places. The ranking leaves out those with less than three quarters of the days of the fullest one.
- The newest year is incomplete until the file made after May 1 of the next. The tools give it only if asked, and say so.
- EPA applies today's index to every year, so past figures differ from those published at the time. The network of PM2.5 monitors was set up from 1999 to 2001, and earlier years rest on other pollutants. Since 2021 the index leaves out sulfur dioxide.
- EPA's [AirData](https://rconnect-public.epa.gov/AirData/) web tool leaves out days with incomplete readings, so some of its counts of days differ from the files by a few days.
- Not covered: concentrations of each pollutant, daily figures, forecasts, emissions, and figures for a state or the nation.
- The archive below does not keep these files.

UnitedStats is not affiliated with or endorsed by EPA.

## Profile of a place

`us_get_place_profile` answers "tell me about Cook County" in one call. It takes one state or county and reads the same files as the agencies' own tools:

| Figure | State | County |
|---|---|---|
| Population, growth, and migration within the country and from abroad | Population Estimates | Population Estimates |
| Household income, rent, home values, homeowners, bachelor's degrees, foreign-born people | ACS | ACS |
| Poverty | ACS | SAIPE |
| Adults with obesity and who smoke | CDC survey (BRFSS) | CDC model (PLACES) |
| Area in drought | Drought Monitor | Drought Monitor |
| House prices over a year | FHFA | None published in this index |
| Days with good air | None published | EPA |

- Each figure has the national one of the same period beside it, its own citation, and what to pass to `check_answer` and `reproduce_code`. CDC's survey of the states has no national rate, so its median of the states takes that place and says so.
- `comparison` says above or below only if the margins of error allow it: a test at the 90 percent level for the ACS, and intervals that do not overlap for SAIPE and PLACES. Figures without a margin are compared only where they are counts from records or areas on a map.
- The ACS figures are from the newest year. A county too small for it, under 65,000 people, gets the five-year average, and so does the nation beside it.
- A source that fails, or takes more than 60 seconds, is listed in `missing` with the reason, and the rest is returned.
- Unemployment is not in it, because of the [daily limit of BLS](#bls-limits). The answer gives the series to ask `bls_get_series` for.

## Profile of a country

`us_get_country_profile` answers "what ties Ecuador and the United States?" in one call. It takes one country, Ecuador if none is given, and needs no key:

| Figure | Source | What it is |
|---|---|---|
| Exports, imports and balance in goods | Census, [trade by country](https://www.census.gov/foreign-trade/balance/c3310.html) | The last full year and the year so far. Imports are general imports |
| The five largest products each way | Census, [imports](https://www.census.gov/foreign-trade/statistics/product/enduse/imports/enduse_imports.xlsx) and [exports](https://www.census.gov/foreign-trade/statistics/product/enduse/exports/enduse_exports.xlsx) by end-use category | The newest full year |
| Calculated duty and average duty rate | Census, the [monthly file of imports](https://www.census.gov/foreign-trade/data/IMDB.html) | The year so far. Duty divided by the customs value of all the imports for consumption, beside the rate of all countries |
| People born there, and the five states where most live | ACS table B05006, one year | Born there and not a U.S. citizen at birth, with the margin of error |
| People of that origin | ACS table B03001, one year | Hispanic or Latino people who give that origin, wherever they were born, with the margin of error. Only for Spanish-speaking countries |

- **The average duty rate is not the legal tariff.** It says what was estimated on the goods that did enter, those free of duty included. The [Harmonized Tariff Schedule](https://hts.usitc.gov/) has the legal rates, and no tool here reads it.
- **Calculated duty is not duty paid.** Census [says](https://www.census.gov/foreign-trade/guide/sec2.html) that it does not necessarily reflect it. It includes the additional duties of chapter 99 where Census accepted them, and leaves out antidumping and countervailing duties.
- **There are no duties by product.** Census has them in a file of 2 GB for each month, too large for this server. `census_get_api_data` can read them with a person's own free Census key: dataset `timeseries/intltrade/imports/hs`, variable `CAL_DUT_YR`.
- The monthly zip has over 200 MB, and the file by country inside it 130 KB, so only that part is downloaded. Census's site was quick with the newest month on December 31, 2026, and took from seconds to minutes with older ones, or failed. If it does not answer, the profile says so in `missing` and gives the rest.
- Census lists the monthly files on its page with months of delay. The tool looks for the newest month of the totals by country, and then for the two before. The site at times denies a file that it has, so the tool asks five times, and a warning says when it gave an older month.
- People born in a country and people of its origin overlap. They are never added.
- `census_get_trade_by_product` has ten years of about 140 categories, and `census_get_import_duties` any year since 2010 that Census's site gives.
- Not covered: services, remittances, investment, and trade by state or port.

## Past versions of figures

Agencies replace old figures when they revise them. The `Archive` workflow downloads the files listed in `unitedstats/archive/files.py` twice a day and keeps a dated copy of each one that changed. The copies are attached to one GitHub release per year (`archive-2026`), and the index is `index.json` on the `archive` branch. The server reads both with no account.

- The archive starts with its first copy. It cannot answer for earlier dates, and `us_get_vintage` says so.
- BLS blocks automated downloads of its files from cloud machines, so the BLS copy is the API's reply for the headline series, with ten years of data.
- If a file fails to download or its layout changes, the workflow run fails. The other files are still kept.

To repeat the figures of a paper after the agency revises them, pass `as_of` to `reproduce_code`, with a date such as `2026-12-23`. The script then downloads the copy that was current that day, compares its checksum, and gives the same figures every time. It needs neither this server nor a key.

- It works for `bls_get_series` and `bls_get_latest` (headline series), `census_get_trade`, `census_get_indicators`, the two FHFA price tools, `frb_get_series` (G.17, G.19 and H.6), `frb_get_wealth_distribution`, the two NOAA tools (states, average temperature and precipitation), and `calc_real_values` with any of BLS, Census trade and FHFA.
- Anything else is refused with the reason, so a script never mixes a dated copy with current figures.
- It needs the public copies on GitHub, so it is off when `UNITEDSTATS_ARCHIVE_DIR` is set.

To keep copies in your own folder, run `uv run python -m unitedstats.archive.collect FOLDER` and set `UNITEDSTATS_ARCHIVE_DIR` to that folder.

### Payroll jobs since 1964

`phillyfed_get_payroll_revisions` reads one file of the [Real-Time Data Set for Macroeconomists](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/employ) of the Philadelphia Fed, which needs no key. It has national payroll jobs, seasonally adjusted, as every jobs report since December 1964 gave them.

- The Philadelphia Fed adds each report at the end of its month. Until then the newest one is missing, and the result says where the file ends.
- The file has the month of each report and not the day.
- A change takes both months from the same report, as BLS does. Subtracting the first figures of two months gives another number.
- A month without a jobs report, such as October 2025, is not counted as a release.
- The [terms](https://www.philadelphiafed.org/about-us/privacy-notice) allow informational, educational and research use only. Every result carries them.
- UnitedStats is not affiliated with or endorsed by the Philadelphia Fed.

### GDP growth since 1965

`phillyfed_get_gdp_revisions` reads the [file for real GDP](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/routput) of the same data set, under the same terms. It gives growth from the quarter before, at an annual rate, in BEA's first (advance), second and third estimates and in the newest version.

- It has past estimates only. It is not a source of current GDP: BEA may have published since the file was updated, and without a [BEA key](#gdp-and-income-with-a-bea-key) `plan_query` lists current GDP as not covered.
- Each version is what stood in the middle of a month, before BEA's release at the end of it. The advance estimate for the third quarter is the version of mid-November.
- After a government shutdown BEA publishes late, so a quarter has no first, second and third estimate. The result says so and gives the month of each version.
- Levels are in the prices of the base year of their time. Compare growth between versions, not levels.
- Until November 1991 the figures are for gross national product (GNP), BEA's headline measure then.

## GDP and income, with a BEA key

The Bureau of Economic Analysis asks for a key in every request to its [data API](https://apps.bea.gov/API/). It is free:

1. Ask for it at <https://apps.bea.gov/API/signup/>, and open the link in the email that brings it. It does not work before that.
2. Set it as `BEA_API_KEY` in the settings of your AI program, and restart the server.

Three tools then appear:

- `bea_search_tables` finds a table by its subject, with no request to BEA, and lists the numbered lines of one.
- `bea_get_table` returns lines of the 310 national tables: GDP, personal income and saving, consumer spending, PCE prices, investment, profits, government, foreign transactions. By year, quarter or month.
- `bea_get_state_data` returns one line of a table for the states, the District of Columbia, BEA's eight regions and the nation: GDP, personal income, consumer spending, price levels and income adjusted for prices.

`reproduce_code` writes scripts that read your key from `BEA_API_KEY`, and `check_answer` reads the figures again.

- **Units.** BEA gives the scale of each figure apart, as a power of ten. The results join both, as in "Millions of dollars".
- **Annual rates.** Most quarterly and monthly amounts, and the growth of real GDP, are at annual rates. The results warn about it.
- **Computed.** `percent_change` in `bea_get_state_data` is computed by this server, not published by BEA.
- **Missing.** Codes such as (NA) or (D) become an empty value with their meaning, never zero.
- **Limits.** BEA grants each key 100 requests, 100 MB and 30 errors a minute, and blocks it above that. The server stays under them for all its callers together, sends one request at a time, keeps each answer until the next release, and says how long to wait. Several copies of the server with one key do not know of each other.
- **Not covered.** Counties and metro areas, Puerto Rico and the other territories, industry accounts, trade in services, and earlier estimates. For those of GDP growth, see [GDP growth since 1965](#gdp-growth-since-1965).

BEA's terms allow this use and ask for its notice, which every result carries: "This product uses the Bureau of Economic Analysis (BEA) Data API but is not endorsed or certified by BEA."

**Not verified without a key.** This was written from BEA's [API guide](https://apps.bea.gov/api/_pdf/bea_web_service_api_user_guide.pdf) and the pages of its [Python program](https://us-bea.github.io/beaapi/). No answer of the real API has been read, so these are still to be proved:

- the names of the fields, the text of the units, the format of months and the encoding of the answers;
- the codes of the errors, and whether they come with HTTP 200;
- how long BEA blocks a key: its guide says about a minute, and its program an hour;
- that the API serves `SARPI` and `SAIRPD`, which BEA's releases name and its guide does not, and each of the other listed tables;
- the line numbers that `plan_query` asks for;
- every figure.

`scripts/live_check_bea.py` checks them with a key, and the "Live BEA check" workflow runs it once the repository has the secret `BEA_API_KEY`.

## Release calendar

`us_get_release_calendar` reads the calendars of BEA and of the Census economic indicators as they stand, with no key. BLS refuses cloud machines on its website, so its dates are a copy, in `unitedstats/calendar/dates.py`, with those of the Federal Reserve. Every answer with a copied date says so.

Each November, copy the next year there from the [BLS](https://www.bls.gov/schedule/), [FOMC](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) and OMB ("Principal Federal Economic Indicators") schedules, and update the OMB address in that file. The "Live calendar check" workflow runs every month, compares the copy with the OMB schedule, and fails once less than two months are left.

## Definitions and methods

`us_search_docs` searches the text of these documents. The `Documents` workflow reads them every Monday and keeps the text in `library.json.gz` on the `docs` branch, where the server finds it with no account.

| Agency | Documents |
|---|---|
| Census Bureau | ACS subject definitions and accuracy of the data, CPS subject definitions, population estimates methods, foreign trade definitions, business formation definitions, methods of housing starts and new home sales |
| Bureau of Economic Analysis | Glossary, and the 14 chapters of the NIPA Handbook on the national accounts |
| Federal Reserve Board | Methods of industrial production (G.17), consumer credit (G.19), the money stock (H.6), exchange rates (H.10) and the distribution of household wealth |
| New York Fed | Data dictionary and technical notes of the household debt report |
| FHFA | House price index questions and answers |

- BLS refuses cloud machines on its website, so its Handbook of Methods is not copied. The search names the chapter to open.
- Each document is listed in `unitedstats/docs/documents.py`. Three Census addresses have the year in them. Update the ACS ones each September and the population one each December.
- If a document fails, the workflow run fails and the text of the last run stays.

To build the library yourself, run `uv run python -m unitedstats.docs.collect library.json.gz` and set `UNITEDSTATS_DOCS_FILE` to that file.

## Charts

`make_chart` takes a data tool and its arguments, fetches the figures and returns a [Vega-Lite](https://vega.github.io/vega-lite/) chart with the data inside, so no one retypes a number. Any program that draws Vega-Lite can show it. Without one, paste `spec` in the [Vega editor](https://vega.github.io/editor/).

- The title has the measure and the period, the axis has the unit, and the source and the agency's notice are under the chart.
- Bars start at zero. The axis of a line may not, and then the chart says so.
- The line stops where a figure is missing. A place with no figure stays in the ranking as "no figure".
- Margins of error are drawn when the answer has them. A margin made from a standard error is 1.96 times that error, and the chart says so.
- Hollow points and pale bars are preliminary figures, forecasts or periods that are not over. The line does not join a period that is not over to the ones before it.
- Up to three lines share a chart, in colors that people with color blindness can tell apart. From four to twelve, each gets a panel with the same scale. Bars hold up to 60 places.
- It refuses series with different units, a single figure, and answers over 1,000 points or 80 KB, and says what to ask for instead.
- It does not draw maps, or the tools whose answers are a table with several units, a test or a list.

To add a tool, describe its answer in `unitedstats/chart/shapes.py`. `tests/test_chart.py` fails until each data tool is there or in `NOT_DRAWN` with a reason.

## Stata do-files

`reproduce_code` with `language` set to `stata` writes a do-file for these tools. It uses only commands that come with Stata, with no package and no Python, and needs Stata 18 or newer.

- `census_get_trade`
- `fhfa_get_house_prices`, `fhfa_rank_house_prices`
- `irs_get_state_income`
- `nyfed_get_rates`
- `treasury_get_debt`, `treasury_get_budget`, `treasury_get_budget_breakdown`, `treasury_get_interest_rates`, `treasury_get_interest_expense`

For any other tool it says that there is no Stata version and offers Python or R. Some of them cannot have one:

- `www2.census.gov`, which has the population estimates, the American Community Survey, SAIPE and County Business Patterns, refuses Stata's own downloads. We do not hide what is asking.
- BLS answers in JSON and the Federal Reserve in XML, which plain Stata does not read.
- The zip files of the Census indicators hold a file that Stata would write outside your folder.
- The dated copies that `as_of` reads are packed with gzip, which Stata cannot open.

The rest are not written yet.

`all`, the default, gives Python and R. Ask for `stata` by name. The tests check the text of the do-files but do not run Stata. After changing one, run it and compare its figures with the tool's.

## Adding an agency

Each agency is a folder like `unitedstats/bls/`: `client.py` fetches and checks, `schemas.py` defines the results, `tools.py` holds the tools and `scripts.py` writes the code for `reproduce_code`. Then:

1. Add the tools to `unitedstats/server.py`, with the everyday words for them in each docstring. `search_tools` matches on those words.
2. Add the script builders to `BUILDERS` in `unitedstats/reproduce/tools.py`. If plain Stata can read the files, and the agency answers it, add a do-file with `unitedstats/reproduce/stata.py` and name the tool in `WITH_STATA`.
3. Write a reader that returns its series in the shape `Reading` in `unitedstats/answer_check/schemas.py`, as `unitedstats/frb/checks.py` does, and add it to `READERS` in `unitedstats/answer_check/tools.py`. Say how its series are written in `SERIES_IDS`, and add one of each kind to `scripts/live_check_answers.py`. Until then `check_answer` lists the agency's figures as not checked.
4. Add its topics to `unitedstats/planner/topics.py`, any everyday words for them to `wording.py`, and remove them from `NOT_COVERED` there. Add their Spanish words to `unitedstats/planner/spanish.py` and a question to `tests/test_spanish.py`, which fails until each topic has one.
5. If it publishes files that get revised, describe them in an `archive.py` like `unitedstats/bls/archive.py` and add them to `unitedstats/archive/files.py`. Let its script builders take `pins`, as `unitedstats/fhfa/scripts.py` does, and add a case to `scripts/live_check_copies.py`; `tests/test_pins.py` fails until each file has one.
6. Add its glossary and methods to `unitedstats/docs/documents.py`, with a question in `scripts/live_check_docs.py`.
7. In `benchmark/questions.py`, replace `waiting_for` with `compute` in the checks the agency can now answer.
8. Describe it in English and Spanish in `site/content.toml`, for the website. Its tools and its `NOTICE` appear there by themselves.
9. Say how its answers are drawn in `unitedstats/chart/shapes.py`.
10. Give each new topic a block in `site/coverage.toml`: its name in Spanish, a question to ask, its places and its years. The website is not built without it. If a gap is new, or a topic needs a person's own key, add its Spanish name to `[gaps]` in `site/content.toml`; if one is gone, remove it there.

Every result with figures carries a `Provenance` block and a citation. Searches, which only name series, places or datasets, need not. The weekly workflow runs every `scripts/live_check*.py`, so a new one needs no other setup. Errors are raised, never returned.

Checks: `uv run ruff check . && uv run ruff format --check . && uv run mypy unitedstats && uv run pytest -n auto`. The R scripts are tested only where R, dplyr, httr2, jsonlite, readxl and xml2 are installed.

## Benchmark questions

`benchmark/questions.py` holds the first ten questions, whose answers were read on the agencies' own pages, each with the usual wrong answer. The command below asks `plan_query` each one, runs the planned calls, and compares the figures. It needs no key and no AI model, so it tests the server's data and warnings, not what a model writes with them.

```bash
uv run python -m benchmark                # saved replies, no network
uv run python -m benchmark --live FILE    # asks the four BLS questions now, saves BLS's replies in FILE
```

| Result | Meaning |
|---|---|
| PASS | The server's data gives the known answer |
| FAIL | It does not, or a warning is missing |
| REVISED | The live figure differs by no more than a revision could explain, after a date on which the agency announced one |
| PENDING | The server has no data for it yet |

`benchmark/wide.py` adds questions 11 to 66, over the agencies added first, worded as a person would ask them. Each one is judged on two things: the plan (does `plan_query` name the right tool, give the warning, or say it has no data?) and the figures. If the plan's own calls do not return a figure, the run asks the right tool directly, so a bad plan is not mistaken for a wrong figure.

```bash
uv run python -m benchmark --wide plan    # only the plans, no network
uv run python -m benchmark --wide live    # the figures too, from every agency now
```

The `Live benchmark` workflow runs the second one and shows the table on its run page. It stops with an error if a figure is wrong or a tool does not answer. The plans known to fail are listed in `tests/test_benchmark.py`.

`benchmark/fresh.py` holds more questions that judge only the plan. There were 120 of them, written before any of them was run, because a question used to correct `plan_query` no longer says how it does with a new one. The first 60 scored 42 and were then corrected against. The other 60, never seen before those corrections, scored 37 after them and 33 on the code before them. So `plan_query` was changed to go to the nearest topic, and to say that it is a guess, when it recognizes no phrase. Another 60 new questions scored 43 with that and 35 on the code before it, so about three in ten new wordings were still missed. Some of those misses were then corrected as well. Once seen, the questions only guard against going back, so the file keeps one for each tool and language. To measure it again, write new questions.

### Examination

`benchmark/exam` holds 133 newer questions, 92 in English and 41 in Spanish, over every agency the server read at the time. Energy, colleges, crimes known to police and campaign money came later and have none. Their answers were read in the agencies' own files and pages and saved in Git before any question was asked of the server. An answer counts only if a second page or a recomputation agrees, so 15 are shown and not counted: the four BLS questions, because bls.gov refuses programs and a person has to check them, and 11 others.

The examination has three scores, and they are never added:

| Score | What it asks | Command |
|---|---|---|
| Plan | Does `plan_query` name the right tools, or say that the server has no data? | `uv run python -m benchmark.exam plan` |
| Data | Do the right tools return the figure, unit, period and warning? | `uv run python -m benchmark.exam data` |
| Reply | Is what an assistant writes right? | `uv run python -m benchmark.exam reply FILE` |

Results of December 26, 2026, on the questions that count:

| Score | Open part | Held-out part |
|---|---|---|
| Plan | 65 of 79, 82% (72 to 89%) | 34 of 39, 87% (73 to 94%) |
| Data | 59 of 65, 91% (81 to 96%) | 32 of 34, 94% (81 to 98%) |
| Reply | no assistant has been examined yet | no assistant has been examined yet |

The range is a 95% interval. The commands also give each class and source, but most have fewer than ten questions, so a small difference there proves nothing. Two of the wrong answers in the open part of the data score are not faults of the server's figures: FEMA's count of its records was wrong that day, which the server now allows for, and the Federal Highway Administration has revised a figure since the answer was read. The 6 questions that need BLS or USDA are counted apart and asked only with `--ask BLS USDA`. The 13 questions with no answer on the server have no data to check. One of them, `bjs-5`, has data since the FBI's cities were added, and counts as a wrong plan.

A third of the questions, drawn at random, is in `held_out.toml`. The commands show only their total. Do not correct the server against them: a question used for that no longer says how the server does with a new one.

To examine an assistant:

1. `uv run python -m benchmark.exam sheet with.json` writes the questions without answers. Make a second copy, `without.json`.
2. Ask each question in a new conversation, with the server connected, and paste the reply in `with.json`. Do the same with the same model and no server for `without.json`, and set `with_server` to `false` there. Give both the same other tools. Keep this repository and web search out of reach, because the answers are here.
3. `uv run python -m benchmark.exam reply with.json --without without.json` grades both. It counts the questions right only with the server and right only without it.

No AI model does the grading. The rules look for the figure within its rounding, its unit and direction, and the conclusion, and count apart whether the reply gives the period, the source and the margin of error. They can be fooled by a reply that lists many figures, so read some replies too.

CI runs the saved version of the first ten, and the plans of the rest, in `tests/test_benchmark.py`. The saved replies are from December 2026 and stay fixed, so the answers do not move when an agency revises them.

## Website

`site/pages/` holds the text in English and Spanish, and `site/layout.html` what every page shares. The logo is `unitedstats/logo.svg`, which the server also sends to its clients. The tools, counts and benchmark results come from the code, so they follow it. `site/coverage.toml` says for which places and years each topic of the planner has figures, and `scripts/site_coverage.py` compares it with the code: the build stops, and lists what to change, if a topic is missing or a year is not the one in the code.

A link can open the tools page already filtered: `tools.html?q=rent`, `?subject=health` or `?place=county`, or several together.

```bash
uv run python -m scripts.build_site      # writes build/site, no network
```

The charts use answers saved in `site/examples/`, from the calls in `site/examples.toml`. The `Website examples` workflow runs those calls against the agencies again. If a new answer contradicts a sentence on the page, the build stops and says which one.

The build also writes `sitemap.xml`, `404.html` and [`llms.txt`](https://laboratoriolide.github.io/unitedstats-mcp/llms.txt), a summary of the tools and sources for AI assistants, with `scripts/site_files.py`. `tests/test_site.py` stops a broken link or anchor, a page without a description or without its other language, a chart without its figures in text, and colors that are hard to read.

The `Website` workflow publishes it on GitHub Pages after CI passes on `main`.

### Barometer page

`site/pages/barometer.html` shows how the US economy is doing. Its figures and sentences are computed by `scripts/barometer.py` from the answers in `site/barometer/`, and nothing is typed by hand. This asks the agencies again, with one BLS query:

```bash
uv run python -m scripts.capture_barometer          # all of it, or name some parts, such as: retail trade
```

A part is saved whole or not at all. If its agency fails, the page keeps the last good answer and shows its date. The `Website` workflow does this on weekdays after the 8:30 Eastern releases. It keeps the answers in the cache of GitHub Actions and never commits them.

## Independence

UnitedStats is an independent project developed by Daniel Sánchez at Laboratorio LIDE. It is not affiliated with or endorsed by any US government agency.

## Licence

The code is under the [MIT licence](https://github.com/laboratoriolide/unitedstats-mcp/blob/main/LICENSE). Parts of it come from [MapleStats](https://github.com/dsanchezp18/maplestats-mcp), copyright 2026 Daniel Sánchez Pazmiño, also MIT. The data keeps each agency's own terms, which every result states.
