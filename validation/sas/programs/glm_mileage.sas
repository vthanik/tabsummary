/* glm_mileage. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data glm_mileage;
  input mph mpg @@;
datalines;
20 15.4 30 20.2 40 25.7 50 26.2 50 26.6 50 27.4 55 . 60 24.8
;
%start(glm_mileage)
%keep(OverallANOVA FitStatistics ParameterEstimates)
proc glm data=glm_mileage;
  model mpg=mph mph*mph / solution;
run;
quit;
%done()
%show
