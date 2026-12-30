// Draws a model to an image with the same engine, materials and lighting as the app.
// The app's viewer (app/.../viewer/ModelScene.kt) is the reference; keep the two in step.
//
// Usage: preview <scene-file>
// Scene file: one instruction per line.
//   glb <path> | env <ktx path> | materials <dir> | out <rgba path> | bounds <txt path>
//   size <w> <h>
//   camera <eye xyz> <target xyz> <vertical fov degrees> <near> <far>
//   light <direction xyz> <lux> <environment intensity> <ground shadow strength>
//   coat <part id> <linear r g b> <strength> <highlight>
//   ghost <cover id>            draw see-through
//   open <cover id>             play its open animation to the end
#include <filament/Camera.h>
#include <filament/ColorGrading.h>
#include <filament/Engine.h>
#include <filament/IndexBuffer.h>
#include <filament/IndirectLight.h>
#include <filament/LightManager.h>
#include <filament/Material.h>
#include <filament/MaterialInstance.h>
#include <filament/RenderableManager.h>
#include <filament/Renderer.h>
#include <filament/Scene.h>
#include <filament/SwapChain.h>
#include <filament/Texture.h>
#include <filament/ToneMapper.h>
#include <filament/TransformManager.h>
#include <filament/VertexBuffer.h>
#include <filament/View.h>
#include <filament/Viewport.h>
#include <gltfio/Animator.h>
#include <gltfio/AssetLoader.h>
#include <gltfio/FilamentAsset.h>
#include <gltfio/FilamentInstance.h>
#include <gltfio/ResourceLoader.h>
#include <gltfio/TextureProvider.h>
#include <gltfio/materials/uberarchive.h>
#include <ktxreader/Ktx1Reader.h>
#include <math/mat4.h>
#include <math/vec3.h>
#include <utils/EntityManager.h>
#include <utils/NameComponentManager.h>

#include <algorithm>
#include <cfloat>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <vector>

using namespace filament;
using namespace filament::math;
using namespace filament::gltfio;
using utils::Entity;

static std::vector<uint8_t> readFile(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    if (!in) { std::cerr << "Cannot read " << path << "\n"; std::exit(2); }
    return { std::istreambuf_iterator<char>(in), {} };
}

// Filament's window code refers to X11. Nothing here opens a window, so this is never called.
extern "C" int XGetWindowAttributes(void*, unsigned long, void*) { return 0; }

struct Coat { float3 tint; float strength; float highlight; };

int main(int argc, char** argv) {
    if (argc != 2) { std::cerr << "usage: preview <scene-file>\n"; return 2; }
    std::string glb, env, materials, out, boundsPath;
    uint32_t w = 800, h = 800;
    float3 eye{ 0, 1, 4 }, target{ 0 }, sunDir{ -0.5f, -1, -0.6f };
    float fov = 35, near = 0.05f, far = 100, lux = 60000, envIntensity = 25000, ground = 0.32f;
    std::map<std::string, Coat> coats;
    std::set<std::string> ghosts, opens;
    std::ifstream sceneFile(argv[1]);
    for (std::string line; std::getline(sceneFile, line);) {
        std::istringstream s(line);
        std::string op, id;
        s >> op;
        auto rest = [&] { std::string v; std::getline(s >> std::ws, v); return v; };
        if (op == "glb") glb = rest();
        else if (op == "env") env = rest();
        else if (op == "materials") materials = rest();
        else if (op == "out") out = rest();
        else if (op == "bounds") boundsPath = rest();
        else if (op == "size") s >> w >> h;
        else if (op == "camera") s >> eye.x >> eye.y >> eye.z >> target.x >> target.y >> target.z >> fov >> near >> far;
        else if (op == "light") s >> sunDir.x >> sunDir.y >> sunDir.z >> lux >> envIntensity >> ground;
        else if (op == "coat") { Coat c; s >> id >> c.tint.x >> c.tint.y >> c.tint.z >> c.strength >> c.highlight; coats[id] = c; }
        else if (op == "ghost") { s >> id; ghosts.insert(id); }
        else if (op == "open") { s >> id; opens.insert(id); }
        else if (!op.empty()) { std::cerr << "Unknown instruction: " << op << "\n"; return 2; }
    }

    Engine* engine = Engine::create(Engine::Backend::VULKAN);
    if (!engine) { std::cerr << "No Vulkan driver\n"; return 3; }
    auto& tcm = engine->getTransformManager();
    auto& rcm = engine->getRenderableManager();
    auto& em = utils::EntityManager::get();
    Scene* scene = engine->createScene();

    auto loadMaterial = [&](const char* name) {
        auto bytes = readFile(materials + "/" + name + ".filamat");
        return Material::Builder().package(bytes.data(), bytes.size()).build(*engine);
    };
    Material* coatMaterial = loadMaterial("coat");
    Material* ghostMaterial = loadMaterial("ghost");
    Material* groundMaterial = loadMaterial("ground");

    // Two copies share the same geometry: the photo-real model, and the status coat over it.
    auto* provider = createUbershaderProvider(engine, UBERARCHIVE_DEFAULT_DATA, UBERARCHIVE_DEFAULT_SIZE);
    auto* loader = AssetLoader::create({ engine, provider, new utils::NameComponentManager(em) });
    auto bytes = readFile(glb);
    FilamentInstance* copies[2] = {};
    FilamentAsset* asset = loader->createInstancedAsset(bytes.data(), bytes.size(), copies, 2);
    if (!asset) { std::cerr << "Not a readable model: " << glb << "\n"; return 4; }
    ResourceLoader resources({ engine, nullptr, true });
    auto* stb = createStbProvider(engine);
    resources.addTextureProvider("image/png", stb);
    resources.addTextureProvider("image/jpeg", stb);
    if (!resources.loadResources(asset)) { std::cerr << "Model resources failed to load\n"; return 4; }

    for (auto* copy : copies) {
        Animator* animator = copy->getAnimator();
        for (size_t i = 0; i < animator->getAnimationCount(); i++) {
            std::string name = animator->getAnimationName(i);
            bool open = name.rfind("open_", 0) == 0 && opens.count(name.substr(5));
            animator->applyAnimation(i, open ? animator->getAnimationDuration(i) : 0.0f);
        }
    }

    struct Owner { std::string part, cover; };
    auto ownerOf = [&](Entity e) {
        Owner o;
        for (Entity at = e; at; at = tcm.getParent(tcm.getInstance(at))) {
            const char* raw = asset->getName(at);
            std::string name = raw ? raw : "";
            if (name.rfind("part_", 0) == 0) { o.part = name.substr(5); break; }
            if (name.rfind("cover_", 0) == 0 && o.cover.empty()) o.cover = name.substr(6);
        }
        return o;
    };

    MaterialInstance* ghostInstance = ghostMaterial->createInstance();
    ghostInstance->setParameter("tint", float3{ 0.45f, 0.6f, 0.75f });
    std::map<std::string, std::pair<float3, float3>> bounds;
    for (int layer = 0; layer < 2; layer++) {
        const Entity* entities = copies[layer]->getEntities();
        for (size_t i = 0; i < copies[layer]->getEntityCount(); i++) {
            Entity e = entities[i];
            auto r = rcm.getInstance(e);
            if (!r) continue;
            Owner o = ownerOf(copies[0]->getEntities()[i]);  // both copies list nodes in the same order
            bool ghost = !o.cover.empty() && ghosts.count(o.cover);
            if (layer == 0) {
                if (ghost) {
                    for (size_t p = 0; p < rcm.getPrimitiveCount(r); p++) rcm.setMaterialInstanceAt(r, p, ghostInstance);
                    rcm.setCastShadows(r, false);
                    rcm.setPriority(r, 6);
                }
                Box box = rcm.getAxisAlignedBoundingBox(r);
                mat4f m = tcm.getWorldTransform(tcm.getInstance(e));
                for (const std::string& id : { o.part, std::string("__model__") }) {
                    if (id.empty()) continue;
                    auto& b = bounds.try_emplace(id, float3{ FLT_MAX }, float3{ -FLT_MAX }).first->second;
                    for (int c = 0; c < 8; c++) {
                        float3 corner = box.center + box.halfExtent * float3{ c & 1 ? 1 : -1, c & 2 ? 1 : -1, c & 4 ? 1 : -1 };
                        float3 world = (m * float4{ corner, 1 }).xyz;
                        b.first = min(b.first, world);
                        b.second = max(b.second, world);
                    }
                }
                scene->addEntity(e);
            } else if (!o.part.empty() && coats.count(o.part) && !ghost) {
                const Coat& c = coats[o.part];
                MaterialInstance* mi = coatMaterial->createInstance();
                mi->setParameter("tint", c.tint);
                mi->setParameter("strength", c.strength);
                mi->setParameter("highlight", c.highlight);
                for (size_t p = 0; p < rcm.getPrimitiveCount(r); p++) rcm.setMaterialInstanceAt(r, p, mi);
                rcm.setCastShadows(r, false);
                rcm.setPriority(r, 5);
                scene->addEntity(e);
            }
        }
    }
    if (!boundsPath.empty()) {
        std::ofstream f(boundsPath);
        for (auto& [id, b] : bounds)
            f << id << " " << b.first.x << " " << b.first.y << " " << b.first.z << " "
              << b.second.x << " " << b.second.y << " " << b.second.z << "\n";
    }

    // Floor that only catches the shadow.
    Aabb box = asset->getBoundingBox();
    float radius = std::max(length(box.extent()), 0.1f) * 1.8f;
    static const uint32_t indices[] = { 0, 1, 2, 2, 1, 3 };
    float3 corners[] = { { -radius, 0, -radius }, { -radius, 0, radius }, { radius, 0, -radius }, { radius, 0, radius } };
    auto* vb = VertexBuffer::Builder().vertexCount(4).bufferCount(2)
        .attribute(VertexAttribute::POSITION, 0, VertexBuffer::AttributeType::FLOAT3)
        .attribute(VertexAttribute::TANGENTS, 1, VertexBuffer::AttributeType::FLOAT4).build(*engine);
    vb->setBufferAt(*engine, 0, { corners, sizeof(corners) });
    const float q = 0.70710678f;
    static const float4 up[] = { { -q, 0, 0, q }, { -q, 0, 0, q }, { -q, 0, 0, q }, { -q, 0, 0, q } };
    vb->setBufferAt(*engine, 1, { up, sizeof(up) });
    auto* ib = IndexBuffer::Builder().indexCount(6).build(*engine);
    ib->setBuffer(*engine, { indices, sizeof(indices) });
    MaterialInstance* groundInstance = groundMaterial->createInstance();
    groundInstance->setParameter("strength", ground);
    groundInstance->setParameter("radius", radius);
    Entity floor = em.create();
    RenderableManager::Builder(1).boundingBox({ { 0, 0, 0 }, { radius, 0.001f, radius } })
        .material(0, groundInstance).geometry(0, RenderableManager::PrimitiveType::TRIANGLES, vb, ib)
        .receiveShadows(true).castShadows(false).priority(3).build(*engine, floor);
    scene->addEntity(floor);

    auto envBytes = readFile(env);
    image::Ktx1Bundle ktx(envBytes.data(), envBytes.size());
    float3 harmonics[9];
    ktx.getSphericalHarmonics(harmonics);
    Texture* reflections = ktxreader::Ktx1Reader::createTexture(engine, ktx, false, nullptr, nullptr);
    auto* ibl = IndirectLight::Builder().reflections(reflections).irradiance(3, harmonics).intensity(envIntensity).build(*engine);
    scene->setIndirectLight(ibl);
    Entity sun = em.create();
    LightManager::ShadowOptions shadow;
    shadow.mapSize = 2048;
    LightManager::Builder(LightManager::Type::DIRECTIONAL).color({ 1.0f, 0.97f, 0.92f }).intensity(lux)
        .direction(normalize(sunDir)).castShadows(true).shadowOptions(shadow).build(*engine, sun);
    scene->addEntity(sun);

    Camera* camera = engine->createCamera(em.create());
    camera->setProjection(fov, double(w) / h, near, far, Camera::Fov::VERTICAL);
    camera->lookAt(eye, target, { 0, 1, 0 });
    camera->setExposure(16.0f, 1.0f / 125.0f, 100.0f);

    View* view = engine->createView();
    view->setCamera(camera);
    view->setScene(scene);
    view->setViewport({ 0, 0, w, h });
    view->setBlendMode(BlendMode::TRANSLUCENT);
    PBRNeutralToneMapper toneMapper;
    view->setColorGrading(ColorGrading::Builder().toneMapper(&toneMapper).build(*engine));
    MultiSampleAntiAliasingOptions msaa; msaa.enabled = true; msaa.sampleCount = 4;
    view->setMultiSampleAntiAliasingOptions(msaa);
    AmbientOcclusionOptions ao; ao.enabled = true; ao.radius = 0.15f; ao.intensity = 1.0f;
    view->setAmbientOcclusionOptions(ao);
    view->setShadowType(ShadowType::PCFd);

    SwapChain* chain = engine->createSwapChain(w, h, SwapChain::CONFIG_TRANSPARENT | SwapChain::CONFIG_READABLE);
    Renderer* renderer = engine->createRenderer();
    Renderer::ClearOptions clear; clear.clear = true; clear.clearColor = { 0, 0, 0, 0 };
    renderer->setClearOptions(clear);
    std::vector<uint8_t> pixels(size_t(w) * h * 4);
    bool done = false;
    for (int frame = 0; frame < 3; frame++) {
        while (!renderer->beginFrame(chain)) engine->flushAndWait();
        renderer->render(view);
        if (frame == 2) {
            backend::PixelBufferDescriptor pb(pixels.data(), pixels.size(), backend::PixelDataFormat::RGBA,
                backend::PixelDataType::UBYTE, [](void*, size_t, void* user) { *static_cast<bool*>(user) = true; }, &done);
            renderer->readPixels(0, 0, w, h, std::move(pb));
        }
        renderer->endFrame();
        engine->flushAndWait();
    }
    for (int i = 0; i < 100 && !done; i++) { engine->flushAndWait(); engine->pumpMessageQueues(); }
    if (!done) { std::cerr << "The picture never arrived\n"; return 5; }
    std::ofstream o(out, std::ios::binary);
    o.write(reinterpret_cast<char*>(pixels.data()), pixels.size());
    o.close();
    fflush(nullptr);
    std::_Exit(0);
}
