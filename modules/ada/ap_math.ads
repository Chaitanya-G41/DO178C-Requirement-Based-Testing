with Interfaces.C;
package AP_Math is
   function Horizontal_Distance
     (OX, OY, DX, DY : Interfaces.C.C_float) return Interfaces.C.C_float
     with Import, Convention => C, External_Name => "apmath_horizontal_distance";
end AP_Math;
