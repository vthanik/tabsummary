/* glm_iron. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data glm_iron;
  input fe loss @@;
  fe2=fe*fe;
datalines;
0.01 127.6 0.48 124.0 0.71 110.8 0.95 103.9 1.19 101.5 0.01 130.1 0.48 122.0 1.44 92.3 0.71 113.1 1.96 83.7 0.01 128.0 1.44 91.4 1.96 86.2
;
%start(glm_iron)
%keep(OverallANOVA FitStatistics ParameterEstimates)
proc glm data=glm_iron;
  model loss=fe fe2 / solution;
run;
quit;
%done()
%show
