/* multtest_pvalues. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data multtest_pvalues;
  do test=1 to 24;
  input raw_p @@;
  output; end;
datalines;
0.28282 0.30688 0.71022 0.77175 0.78180 0.88581 0.54685 0.84978 0.24228 0.58977 0.03498 0.41607 0.31631 0.05254 0.45061 0.75758 0.12496 0.49485 0.21572 0.50505 0.94372 0.81260 0.77596 0.36889
;
%start(multtest_pvalues)
%keep(PValues)
proc multtest inpvalues=multtest_pvalues holm hoc fdr bon;
run;
%done()
%show
