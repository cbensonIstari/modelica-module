within Examples;
model SpringMassDamper
  parameter Real m = 1.0 "Mass [kg]";
  parameter Real k = 100.0 "Spring constant [N/m]";
  parameter Real d = 0.5 "Damping coefficient [N.s/m]";
  Modelica.Mechanics.Translational.Components.Mass mass(m=m);
  Modelica.Mechanics.Translational.Components.Spring spring(c=k);
  Modelica.Mechanics.Translational.Components.Damper damper(d=d);
  Modelica.Mechanics.Translational.Components.Fixed fixed;
equation
  connect(spring.flange_a, fixed.flange);
  connect(spring.flange_b, mass.flange_a);
  connect(damper.flange_a, fixed.flange);
  connect(damper.flange_b, mass.flange_a);
end SpringMassDamper;
