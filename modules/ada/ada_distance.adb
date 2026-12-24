with Ada.Command_Line;
with Ada.Text_IO;
with Interfaces.C;
with AP_Math;

procedure Ada_Distance is
   use Ada.Command_Line;
   use Interfaces.C;
   Result : C_float;
begin
   if Argument_Count /= 5 or else Argument (1) /= "distance" then
      Set_Exit_Status (Failure);
      return;
   end if;
   Result := AP_Math.Horizontal_Distance
     (C_float'Value (Argument (2)), C_float'Value (Argument (3)),
      C_float'Value (Argument (4)), C_float'Value (Argument (5)));
   Ada.Text_IO.Put_Line ("{""result"":" & C_float'Image (Result) & "}");
exception
   when others => Set_Exit_Status (Failure);
end Ada_Distance;
