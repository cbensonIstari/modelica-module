within Examples;
model DCMotor
  parameter Real R = 2.0 "Resistance [Ohm]";
  parameter Real L = 0.01 "Inductance [H]";
  parameter Real J = 0.01 "Inertia [kg.m2]";
  parameter Real C = 0.001 "Capacitance [F]";
  Modelica.Electrical.Analog.Basic.Resistor resistor(R=R);
  Modelica.Electrical.Analog.Basic.Inductor inductor(L=L);
  Modelica.Mechanics.Rotational.Components.Inertia inertia(J=J);
  Modelica.Electrical.Analog.Basic.Capacitor capacitor(C=C);
equation
  connect(resistor.n, inductor.p);
  connect(inductor.n, emf.p);
  connect(capacitor.p, resistor.n);
end DCMotor;
