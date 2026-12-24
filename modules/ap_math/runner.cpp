#include <cmath>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <string>

extern "C" float apmath_horizontal_distance(float, float, float, float);
int main(int argc, char **argv) {
    if (argc != 6 || std::string(argv[1]) != "distance") return 2;
    const float value = apmath_horizontal_distance(std::strtof(argv[2], nullptr), std::strtof(argv[3], nullptr),
                                                 std::strtof(argv[4], nullptr), std::strtof(argv[5], nullptr));
    if (!std::isfinite(value)) return 3;
    std::cout << "{\"result\":" << std::setprecision(9) << value << "}\n";
}
