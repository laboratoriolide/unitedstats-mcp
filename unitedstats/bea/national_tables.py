"""Titles of BEA's national tables, so that finding one needs no request.

Read on 2026-12-23. The tables whose ID starts with U are BEA's underlying detail.
"""

TITLES = """
T10101 1.1.1. Percent Change From Preceding Period in Real Gross Domestic Product
T10102 1.1.2. Contributions to Percent Change in Real Gross Domestic Product
T10103 1.1.3. Real Gross Domestic Product, Quantity Indexes
T10104 1.1.4. Price Indexes for Gross Domestic Product
T10105 1.1.5. Gross Domestic Product
T10106 1.1.6. Real Gross Domestic Product, Chained Dollars
T10107 1.1.7. Percent Change From Preceding Period in Prices for Gross Domestic Product
T10108 1.1.8. Contributions to Percent Change in the Gross Domestic Product Price Index
T10109 1.1.9. Implicit Price Deflators for Gross Domestic Product
T10110 1.1.10. Percentage Shares of Gross Domestic Product
T10111 1.1.11. Real Gross Domestic Product: Percent Change From Quarter One Year Ago
T10201 1.2.1. Percent Change From Preceding Period in Real Gross Domestic Product by Major Type of Product
T10202 1.2.2. Contributions to Percent Change in Real Gross Domestic Product by Major Type of Product
T10203 1.2.3. Real Gross Domestic Product by Major Type of Product, Quantity Indexes
T10204 1.2.4. Price Indexes for Gross Domestic Product by Major Type of Product
T10205 1.2.5. Gross Domestic Product by Major Type of Product
T10206 1.2.6. Real Gross Domestic Product by Major Type of Product, Chained Dollars
T10301 1.3.1. Percent Change From Preceding Period in Real Gross Value Added by Sector
T10303 1.3.3. Real Gross Value Added by Sector, Quantity Indexes
T10304 1.3.4. Price Indexes for Gross Value Added by Sector
T10305 1.3.5. Gross Value Added by Sector
T10306 1.3.6. Real Gross Value Added by Sector, Chained Dollars
T10401 1.4.1. Percent Change From Preceding Period in Real Gross Domestic Product, Real Gross Domestic Purchases, and Real Final Sales to Domestic Purchasers
T10403 1.4.3. Real Gross Domestic Product, Real Gross Domestic Purchases, and Real Final Sales to Domestic Purchasers, Quantity Indexes
T10404 1.4.4. Price Indexes for Gross Domestic Product, Gross Domestic Purchases, and Final Sales to Domestic Purchasers
T10405 1.4.5. Relation of Gross Domestic Product, Gross Domestic Purchases, and Final Sales to Domestic Purchasers
T10406 1.4.6. Relation of Real Gross Domestic Product, Real Gross Domestic Purchases, and Real Final Sales to Domestic Purchasers, Chained Dollars
T10501 1.5.1. Percent Change From Preceding Period in Real Gross Domestic Product, Expanded Detail
T10502 1.5.2. Contributions to Percent Change in Real Gross Domestic Product, Expanded Detail
T10503 1.5.3. Real Gross Domestic Product, Expanded Detail, Quantity Indexes
T10504 1.5.4. Price Indexes for Gross Domestic Product, Expanded Detail
T10505 1.5.5. Gross Domestic Product, Expanded Detail
T10506 1.5.6. Real Gross Domestic Product, Expanded Detail, Chained Dollars
T10604 1.6.4. Price Indexes for Gross Domestic Purchases
T10607 1.6.7. Percent Change From Preceding Period in Prices for Gross Domestic Purchases
T10608 1.6.8. Contributions to Percent Change in the Gross Domestic Purchases Price Index
T10701 1.7.1. Percent Change From Preceding Period in Real Gross Domestic Product, Real Gross National Product, and Real Net National Product
T10703 1.7.3. Real Gross Domestic Product, Real Gross National Product, and Real Net National Product, Quantity Indexes
T10704 1.7.4. Price Indexes for Gross Domestic Product, Gross National Product, and Net National Product
T10705 1.7.5. Relation of Gross Domestic Product, Gross National Product, Net National Product, National Income, and Personal Income
T10706 1.7.6. Relation of Real Gross Domestic Product, Real Gross National Product, and Real Net National Product, Chained Dollars
T10803 1.8.3. Command-Basis Real Gross Domestic Product and Gross National Product, Quantity Indexes
T10806 1.8.6. Command-Basis Real Gross Domestic Product and Gross National Product, Chained Dollars
T10903 1.9.3. Real Net Value Added by Sector, Quantity Indexes
T10904 1.9.4. Price Indexes for Net Value Added by Sector
T10905 1.9.5. Net Value Added by Sector
T10906 1.9.6. Real Net Value Added by Sector, Chained Dollars
T11000 1.10. Gross Domestic Income by Type of Income
T11100 1.11. Percentage Shares of Gross Domestic Income
T11200 1.12. National Income by Type of Income
T11300 1.13. National Income by Sector, Legal Form of Organization, and Type of Income
T11400 1.14. Gross Value Added of Domestic Corporate Business in Current Dollars and Gross Value Added of Nonfinancial Domestic Corporate Business in Current and Chained Dollars
T11500 1.15. Price, Costs, and Profit Per Unit of Real Gross Value Added of Nonfinancial Domestic Corporate Business
T11600 1.16. Sources and Uses of Private Enterprise Income
T11701 1.17.1. Percent Change From Preceding Period in Real Gross Domestic Product, Real Gross Domestic Income, and Other Major NIPA Aggregates
T11705 1.17.5. Gross Domestic Product, Gross Domestic Income, and Other Major NIPA Aggregates
T11706 1.17.6. Real Gross Domestic Product, Real Gross Domestic Income, and Other Major NIPA Aggregates, Chained Dollars
T20100 2.1. Personal Income and Its Disposition
T20200B 2.2B. Wages and Salaries by Industry
T20301 2.3.1. Percent Change From Preceding Period in Real Personal Consumption Expenditures by Major Type of Product
T20302 2.3.2. Contributions to Percent Change in Real Personal Consumption Expenditures by Major Type of Product
T20303 2.3.3. Real Personal Consumption Expenditures by Major Type of Product, Quantity Indexes
T20304 2.3.4. Price Indexes for Personal Consumption Expenditures by Major Type of Product
T20305 2.3.5. Personal Consumption Expenditures by Major Type of Product
T20306 2.3.6. Real Personal Consumption Expenditures by Major Type of Product, Chained Dollars
T20307 2.3.7. Percent Change From Preceding Period in Prices for Personal Consumption Expenditures by Major Type of Product
T20308 2.3.8. Contributions to Percent Change in Prices for Personal Consumption Expenditures by Major Type of Product
T20311 2.3.11. Real Personal Consumption Expenditures by Major Type of Product: Percent Change from Quarter One Year Ago
T20401 2.4.1. Percent Change From Preceding Period in Real Personal Consumption Expenditures by Type of Product
T20402 2.4.2. Contributions to Percent Change in Real Personal Consumption Expenditures by Type of Product
T20403 2.4.3. Real Personal Consumption Expenditures by Type of Product, Quantity Indexes
T20404 2.4.4. Price Indexes for Personal Consumption Expenditures by Type of Product
T20405 2.4.5. Personal Consumption Expenditures by Type of Product
T20406 2.4.6. Real Personal Consumption Expenditures by Type of Product, Chained Dollars
T20407 2.4.7. Percent Change From Preceding Period in Prices for Personal Consumption Expenditures by Type of Product
T20408 2.4.8. Contributions to Percent Change in Prices for Personal Consumption Expenditures by Type of Product
T20503 2.5.3. Real Personal Consumption Expenditures by Function, Quantity Indexes
T20504 2.5.4. Price Indexes for Personal Consumption Expenditures by Function
T20505 2.5.5. Personal Consumption Expenditures by Function
T20506 2.5.6. Real Personal Consumption Expenditures by Function, Chained Dollars
T20600 2.6. Personal Income and Its Disposition, Monthly
T20700B 2.7B. Wages and Salaries by Industry, Monthly
T20801 2.8.1. Percent Change From Preceding Period in Real Personal Consumption Expenditures by Major Type of Product, Monthly
T20802 2.8.2. Contributions to Percent Change in Real Personal Consumption Expenditures by Major Type of Product, Monthly
T20803 2.8.3. Real Personal Consumption Expenditures by Major Type of Product, Monthly, Quantity Indexes
T20804 2.8.4. Price Indexes for Personal Consumption Expenditures by Major Type of Product, Monthly
T20805 2.8.5. Personal Consumption Expenditures by Major Type of Product, Monthly
T20806 2.8.6. Real Personal Consumption Expenditures by Major Type of Product, Monthly, Chained Dollars
T20807 2.8.7. Percent Change From Preceding Period in Prices for Personal Consumption Expenditures by Major Type of Product, Monthly
T20808 2.8.8. Contributions to Percent Change in Prices for Personal Consumption Expenditures by Major Type of Product, Monthly
T20811 2.8.11. Real Personal Consumption Expenditures by Major Type of Product: Percent Change from Month One Year Ago
T21000 2.10. Distributions of Personal and Disposable Income for Households
T30100 3.1. Government Current Receipts and Expenditures
T30200 3.2. Federal Government Current Receipts and Expenditures
T30300 3.3. State and Local Government Current Receipts and Expenditures
T30400 3.4. Personal Current Tax Receipts
T30500 3.5. Taxes on Production and Imports
T30600 3.6. Contributions for Government Social Insurance
T30700 3.7. Government Current Transfer Receipts
T30800 3.8. Current Surplus of Government Enterprises
T30901 3.9.1. Percent Change From Preceding Period in Real Government Consumption Expenditures and Gross Investment
T30902 3.9.2. Contributions to Percent Change in Real Government Consumption Expenditures and Gross Investment
T30903 3.9.3. Real Government Consumption Expenditures and Gross Investment, Quantity Indexes
T30904 3.9.4. Price Indexes for Government Consumption Expenditures and Gross Investment
T30905 3.9.5. Government Consumption Expenditures and Gross Investment
T30906 3.9.6. Real Government Consumption Expenditures and Gross Investment, Chained Dollars
T31001 3.10.1. Percent Change From Preceding Period in Real Government Consumption Expenditures and General Government Gross Output
T31003 3.10.3. Real Government Consumption Expenditures and General Government Gross Output, Quantity Indexes
T31004 3.10.4. Price Indexes for Government Consumption Expenditures and General Government Gross Output
T31005 3.10.5. Government Consumption Expenditures and General Government Gross Output
T31006 3.10.6. Real Government Consumption Expenditures and General Government Gross Output, Chained Dollars
T31101 3.11.1. Percent Change From Preceding Period in Real National Defense Consumption Expenditures and Gross Investment by Type
T31102 3.11.2. Contributions to Percent Change in National Defense Consumption Expenditures and Gross Investment by Type
T31103 3.11.3. Real National Defense Consumption Expenditures and Gross Investment by Type, Quantity Indexes
T31104 3.11.4. Price Indexes for National Defense Consumption Expenditures and Gross Investment by Type
T31105 3.11.5. National Defense Consumption Expenditures and Gross Investment by Type
T31106 3.11.6. Real National Defense Consumption Expenditures and Gross Investment by Type, Chained Dollars
T31200 3.12. Government Social Benefits
T31300 3.13. Subsidies
T31501 3.15.1. Percent Change From Preceding Period in Real Government Consumption Expenditures and Gross Investment by Function
T31502 3.15.2. Contributions to Percent Change in Real Government Consumption Expenditures and Gross Investment by Function
T31503 3.15.3. Real Government Consumption Expenditures and Gross Investment by Function, Quantity Indexes
T31504 3.15.4. Price Indexes for Government Consumption Expenditures and Gross Investment by Function
T31505 3.15.5. Government Consumption Expenditures and Gross Investment by Function
T31506 3.15.6. Real Government Consumption Expenditures and Gross Investment by Function, Chained Dollars
T31600 3.16. Government Current Expenditures by Function
T31700 3.17. Selected Government Current and Capital Expenditures by Function
T31800A 3.18A. Relation of Federal Government Current Receipts and Expenditures in the National Income and Product Accounts to the Consolidated Cash Statement, Fiscal Years and Quarters
T31800B 3.18B. Relation of Federal Government Current Receipts and Expenditures in the National Income and Product Accounts to the Budget, Fiscal Years and Quarters
T31900 3.19. Relation of State and Local Government Current Receipts and Expenditures in the National Income and Product Accounts to Census Bureau 'Government Finances' Data, Fiscal Years
T32000 3.20. State Government Current Receipts and Expenditures
T32100 3.21. Local Government Current Receipts and Expenditures
T40100 4.1. Foreign Transactions in the National Income and Product Accounts
T40201 4.2.1. Percent Change From Preceding Period in Real Exports and in Real Imports of Goods and Services by Type of Product
T40202 4.2.2. Contributions to Percent Change in Real Exports and Real Imports of Goods and Services by Type of Product
T40203A 4.2.3A. Real Exports and Imports of Goods and Services by Type of Product, Quantity Indexes
T40203B 4.2.3B. Real Exports and Imports of Goods and Services by Type of Product, Quantity Indexes
T40204A 4.2.4A. Price Indexes for Exports and Imports of Goods and Services by Type of Product
T40204B 4.2.4B. Price Indexes for Exports and Imports of Goods and Services by Type of Product
T40205A 4.2.5A. Exports and Imports of Goods and Services by Type of Product
T40205B 4.2.5B. Exports and Imports of Goods and Services by Type of Product
T40206B 4.2.6B. Real Exports and Imports of Goods and Services by Type of Product, Chained Dollars
T4030A 4.3A. Relation of Foreign Transactions in the National Income and Product Accounts to the Corresponding Items in the International Transactions Accounts
T4030B 4.3B. Relation of Foreign Transactions in the National Income and Product Accounts to the Corresponding Items in the International Transactions Accounts
T4030C 4.3C. Relation of Foreign Transactions in the National Income and Product Accounts to the Corresponding Items in the International Transactions Accounts
T50100 5.1. Saving and Investment by Sector
T50203 5.2.3. Real Gross and Net Domestic Investment by Major Type, Quantity Indexes
T50205 5.2.5. Gross and Net Domestic Investment by Major Type
T50206 5.2.6. Real Gross and Net Domestic Investment by Major Type, Chained dollars
T50301 5.3.1. Percent Change From Preceding Period in Real Private Fixed Investment by Type
T50302 5.3.2. Contributions to Percent Change in Real Private Fixed Investment by Type
T50303 5.3.3. Real Private Fixed Investment by Type, Quantity Indexes
T50304 5.3.4. Price Indexes for Private Fixed Investment by Type
T50305 5.3.5. Private Fixed Investment by Type
T50306 5.3.6. Real Private Fixed Investment by Type, Chained Dollars
T50401 5.4.1. Percent Change From Preceding Period in Real Private Fixed Investment in Structures by Type
T50402 5.4.2. Contributions to Percent Change in Real Private Fixed Investment in Structures by Type
T50403 5.4.3. Real Private Fixed Investment in Structures by Type, Quantity Indexes
T50404 5.4.4. Price Indexes for Private Fixed Investment in Structures by Type
T50405 5.4.5. Private Fixed Investment in Structures by Type
T50406 5.4.6. Real Private Fixed Investment in Structures by Type, Chained Dollars
T50501 5.5.1. Percent Change From Preceding Period in Real Private Fixed Investment in Equipment by Type
T50502 5.5.2. Contributions to Percent Change in Real Private Fixed Investment in Equipment by Type
T50503 5.5.3. Real Private Fixed Investment in Equipment by Type, Quantity Indexes
T50504 5.5.4. Price Indexes for Private Fixed Investment in Equipment by Type
T50505 5.5.5. Private Fixed Investment in Equipment by Type
T50506 5.5.6. Real Private Fixed Investment in Equipment by Type, Chained Dollars
T50601 5.6.1. Percent Change From Preceding Period in Real Private Fixed Investment in Intellectual Property Products by Type
T50602 5.6.2. Contributions to Percent Change in Private Fixed Investment in Intellectual Property Products by Type
T50603 5.6.3. Real Private Fixed Investment in Intellectual Property Products by Type, Quantity Indexes
T50604 5.6.4. Price Indexes for Private Fixed Investment in Intellectual Property Products by Type
T50605 5.6.5. Private Fixed Investment in Intellectual Property Products by Type
T50606 5.6.6. Real Private Fixed Investment in Intellectual Property Products by Type, Chained Dollars
T50705A 5.7.5A. Change in Private Inventories by Industry
T50705B 5.7.5B. Change in Private Inventories by Industry
T50706A 5.7.6A. Change in Real Private Inventories by Industry, Chained Dollars
T50706B 5.7.6B. Change in Real Private Inventories by Industry, Chained Dollars
T50805A 5.8.5A. Private Inventories and Domestic Final Sales of Business by Industry
T50805B 5.8.5B. Private Inventories and Domestic Final Sales by Industry
T50806A 5.8.6A. Real Private Inventories and Real Domestic Final Sales of Business by Industry, Chained Dollars
T50806B 5.8.6B. Real Private Inventories and Real Domestic Final Sales by Industry, Chained Dollars
T50809A 5.8.9A. Implicit Price Deflators for Private Inventories by Industry
T50809B 5.8.9B. Implicit Price Deflators for Private Inventories by Industry
T50903 5.9.3. Real Gross Government Fixed Investment by Type, Quantity Indexes
T50904 5.9.4. Price Indexes for Gross Government Fixed Investment by Type
T50905 5.9.5. Gross Government Fixed Investment by Type
T50906 5.9.6. Real Gross Government Fixed Investment by Type, Chained Dollars
T51000 5.10. Changes in Net Stock of Produced Assets (Fixed Assets and Inventories)
T51100 5.11. Capital Transfers Paid and Received, by Sector and by Type
T60100D 6.1D. National Income Without Capital Consumption Adjustment by Industry
T60200D 6.2D. Compensation of Employees by Industry
T60300D 6.3D. Wages and Salaries by Industry
T60400D 6.4D. Full-Time and Part-Time Employees by Industry
T60500D 6.5D. Full-Time Equivalent Employees by Industry
T60600D 6.6D. Wages and Salaries Per Full-Time Equivalent Employee by Industry
T61000D 6.10D. Employer Contributions for Government Social Insurance by Industry
T61100D 6.11D. Employer Contributions for Employee Pension and Insurance Funds by Industry and by Type
T61200D 6.12D. Nonfarm Proprietors' Income by Industry
T61300D 6.13D. Noncorporate Capital Consumption Allowances by Industry
T61400D 6.14D. Inventory Valuation Adjustment to Nonfarm Incomes by Legal Form of Organization and by Industry
T61500D 6.15D. Net Interest by Industry
T61600D 6.16D. Corporate Profits by Industry
T61700D 6.17D. Corporate Profits Before Tax by Industry
T61800D 6.18D. Taxes on Corporate Income by Industry
T61900D 6.19D. Corporate Profits After Tax by Industry
T62000D 6.20D. Net Corporate Dividend Payments by Industry
T62100D 6.21D. Undistributed Corporate Profits by Industry
T62200D 6.22D. Corporate Capital Consumption Allowances by Industry
T70100 7.1. Selected Per Capita Product and Income Series in Current and Chained Dollars
T70201A 7.2.1A. Percent Change From Preceding Period in Real Auto Output
T70201B 7.2.1B. Percent Change From Preceding Period in Real Motor Vehicle Output
T70203A 7.2.3A. Real Auto Output, Quantity Indexes
T70203B 7.2.3B. Real Motor Vehicle Output, Quantity Indexes
T70204A 7.2.4A. Price Indexes for Auto Output
T70204B 7.2.4B. Price Indexes for Motor Vehicle Output
T70205A 7.2.5A. Auto Output
T70205B 7.2.5B. Motor Vehicle Output
T70206B 7.2.6B. Real Motor Vehicle Output, Chained Dollars
T70303 7.3.3. Real Farm Sector Output, Real Gross Value Added, and Real Net Value Added, Quantity Indexes
T70304 7.3.4. Price Indexes for Farm Sector Output, Gross Value Added, and Net Value Added
T70305 7.3.5. Farm Sector Output, Gross Value Added, and Net Value Added
T70306 7.3.6. Real Farm Sector Output, Real Gross Value Added, and Real Net Value Added, Chained Dollars
T70403 7.4.3. Real Housing Sector Output, Real Gross Value Added, and Real Net Value Added, Quantity Indexes
T70404 7.4.4. Price Indexes for Housing Sector Output, Gross Value Added, and Net Value Added
T70405 7.4.5. Housing Sector Output, Gross Value Added, and Net Value Added
T70406 7.4.6. Real Housing Sector Output, Real Gross Value Added, and Real Net Value Added, Chained Dollars
T70500 7.5. Consumption of Fixed Capital by Legal Form of Organization and Type of Income
T70600 7.6. Capital Consumption Adjustment by Legal Form of Organization and Type of Adjustment
T70700 7.7. Business Current Transfer Payments by Type
T70800 7.8. Supplements to Wages and Salaries by Type
T70900 7.9. Rental Income of Persons by Legal Form of Organization and by Type of Income
T71000 7.10. Dividends Paid and Received by Sector
T71100 7.11. Interest Paid and Received by Sector and Legal Form of Organization
T71300 7.13. Relation of Consumption of Fixed Capital in the National Income and Product Accounts to Depreciation and Amortization as Published by the Internal Revenue Service
T71400 7.14. Relation of Nonfarm Proprietors' Income in the National Income and Product Accounts to Corresponding Measures as Published by the Internal Revenue Service
T71500 7.15. Relation of Net Farm Income in the National Income and Product Accounts to Net Farm Income as Published by the U.S. Department of Agriculture
T71600 7.16. Relation of Corporate Profits, Taxes, and Dividends in the National Income and Product Accounts to Corresponding Measures as Published by the Internal Revenue Service
T71700 7.17. Relation of Monetary Interest Paid and Received in the National Income and Product Accounts to Corresponding Measures as Published by the Internal Revenue Service
T71800 7.18. Relation of Wages and Salaries in the National Income and Product Accounts to Wages and Salaries as Published by the Bureau of Labor Statistics
T72000 7.20. Transactions of Defined Benefit and Defined Contribution Pension Plans
T72100 7.21. Transactions of Defined Benefit Pension Plans
T72200 7.22. Transactions of Private Defined Benefit Pension Plans
T72300 7.23. Transactions of Federal Government Defined Benefit Pension Plans
T72400 7.24. Transactions of State and Local Government Defined Benefit Pension Plans
T72500 7.25. Transactions of Defined Contribution Pension Plans
T80103 8.1.3. Real Gross Domestic Product, Quantity Indexes, Not Seasonally Adjusted
T80104 8.1.4. Price Indexes for Gross Domestic Product, Not Seasonally Adjusted
T80105 8.1.5. Gross Domestic Product, Not Seasonally Adjusted
T80106 8.1.6. Real Gross Domestic Product, Chained Dollars, Not Seasonally Adjusted
T80111 8.1.11. Real Gross Domestic Product: Percent Change From Quarter One Year Ago, Not Seasonally Adjusted
T80300 8.3. Federal Government Current Receipts and Expenditures, Not Seasonally Adjusted
T80400 8.4. State and Local Government Current Receipts and Expenditures, Not Seasonally Adjusted
U001A 1AU. Real Manufacturing and Trade Inventories, Seasonally Adjusted, End of Period [Chained 1996 dollars, 1967-96, SIC]
U001A2 1AU2. Real Manufacturing and Trade Inventories, Seasonally Adjusted, End of Period [Chained 2017 dollars, 1967-96, SIC]
U001B 1BU. Real Manufacturing and Trade Inventories, Seasonally Adjusted, End of Period [Chained 2017 dollars, 1997 forward, NAICS]
U001BC 1BUC. Current Dollar Manufacturing and Trade Inventories, Seasonally Adjusted, End of Period [1997 forward, NAICS]
U002AU 2AU. Real Manufacturing and Trade Sales, Seasonally Adjusted at Monthly Rate [Chained 1996 dollars, 1967-96, SIC]
U002AUI 2AUI. Implicit Price Deflators for Manufacturing and Trade Sales [Index base 1996, 1967-96, SIC]
U002BU 2BU. Real Manufacturing and Trade Sales, Seasonally Adjusted at Monthly Rate [Chained 2017 dollars, 1997 forward, NAICS]
U002BUI 2BUI. Implicit Price Deflators for Manufacturing and Trade Sales [Index base 2017, 1997 forward, NAICS]
U003AU 3AU. Real Inventory-Sales Ratios for Manufacturing and Trade, Seasonally Adjusted [Based on chained 1996 dollars, 1967-96, SIC]
U003BU 3BU. Real Inventory-Sales Ratios for Manufacturing and Trade, Seasonally Adjusted [Based on chained 2017 dollars, 1997 forward, NAICS]
U20304 2.3.4U. Price Indexes for Personal Consumption Expenditures by Major Type of Product and by Major Function
U20305 2.3.5U. Personal Consumption Expenditures by Major Type of Product and by Major Function
U20306 2.3.6U. Real Personal Consumption Expenditures by Major Type of Product and by Major Function
U20403 2.4.3U. Real Personal Consumption Expenditures by Type of Product, Quantity Indexes
U20404 2.4.4U. Price Indexes for Personal Consumption Expenditures by Type of Product
U20405 2.4.5U. Personal Consumption Expenditures by Type of Product
U20406 2.4.6U. Real Personal Consumption Expenditures by Type of Product, Chained Dollars
U30400 3.4U. Personal Current Tax Receipts
U30500 3.5U. Taxes on Production and Imports
U30600 3.6U. Contributions for Government Social Insurance
U30700 3.7U. Government Current Transfer Receipts
U30800 3.8U. Current Surplus of Government Enterprises
U31200 3.12U. Government Social Benefits
U31300 3.13U. Subsidies
U32400 3.24U. Federal Grants-in-Aid to State and Local Governments
U32500 3.25U. Compensation of General Government Employees
U4030B 4.3BU. Relation of Foreign Transactions in the National Income and Product Accounts to the Corresponding Items in the International Transactions Accounts
U50203 5.2.3U. Real Gross and Net Domestic Investment by Major Type, Quantity Indexes
U50205 5.2.5U. Gross and Net Domestic Investment by Major Type
U50206 5.2.6U. Real Gross and Net Domestic Investment by Major Type, Chained Dollars
U50404 5.4.4U. Price Indexes for Private Fixed Investment in Structures by Type
U50405 5.4.5U. Private Fixed Investment in Structures by Type
U50406 5.4.6U. Private Fixed Investment in Structures by Type, Chained dollars
U50504 5.5.4U. Price Indexes for Private Fixed Investment in Equipment by Type
U50505 5.5.5U. Private Fixed Investment in Equipment by Type
U50506 5.5.6U. Private Fixed Investment in Equipment by Type, Chained dollars
U50705AM1 5.7.5AM1. Change in Private Inventories by Industry
U50705AM2 5.7.5AM2. Change in Book Value by Industry
U50705AM3 5.7.5AM3. Inventory Valuation Adjustment by Industry
U50705AU1 5.7.5AU1. Change in Private Inventories by Industry
U50705AU2 5.7.5AU2. Change in Book Value by Industry
U50705AU3 5.7.5AU3. Inventory Valuation Adjustment by Industry
U50705BM1 5.7.5BM1. Change in Private Inventories by Industry
U50705BM2 5.7.5BM2. Change in Book Value by Industry
U50705BM3 5.7.5BM3. Inventory Valuation Adjustment by Industry
U50705BU1 5.7.5BU1. Change in Private Inventories by Industry
U50705BU2 5.7.5BU2. Change in Book Value by Industry
U50705BU3 5.7.5BU3. Inventory Valuation Adjustment by Industry
U50706AM 5.7.6AM. Change in Real Private Inventories by Industry
U50706AU 5.7.6AU. Change in Real Private Inventories by Industry
U50706BM 5.7.6BM. Change in Real Private Inventories by Industry
U50706BU 5.7.6BU. Change in Real Private Inventories by Industry
U51100 5.11U. Capital Transfers Paid and Received, by Sector and by Type
U70204 7.2.4U. Price Indexes for Motor Vehicle Output
U70205 7.2.5U. Motor Vehicle Output
U70205S 7.2.5S. Auto and Truck Unit Sales, Production, Inventories, Expenditures, and Price
U70206 7.2.6U. Real Motor Vehicle Output, Chained Dollars
U90100 9.1U. Reconciliation of Percent Change in the CPI with Percent Change in the PCE Price Index
"""

NATIONAL_TABLES = {
    table: f"Table {title}"
    for table, _, title in (line.partition(" ") for line in TITLES.split("\n") if line)
}
