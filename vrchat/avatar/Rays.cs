// Gives an avatar the rays that her body feels walls by (vrchat/feelers.py reads them).
// Put this file into Assets/Editor of the avatar's project, select the avatar in the scene
// and choose "Vanessa / Give it rays". A second time only puts them right.

using System;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;

public static class Rays
{
    const string Holder = "Rays", Folder = "Assets/Vanessa", Distance = "_Distance";

    // Name, height in metres, reach, and the sides in degrees to her right. Fifteen rays in
    // all keep the avatar out of the last performance rank. The reaches stand in feelers.py.
    static readonly (string name, float height, float reach, int[] sides)[] Rows =
    {
        ("High", 1.0f, 6f, Enumerable.Range(0, 12).Select(i => i * 30).ToArray()),
        ("Low", 0.35f, 3f, new[] { 330, 0, 30 }),
    };

    [MenuItem("Vanessa/Give it rays")]
    internal static void Give()
    {
        var chosen = Selection.activeGameObject;
        var avatar = chosen ? chosen.GetComponentInParent<VRCAvatarDescriptor>() : null;
        avatar = avatar ? avatar : UnityEngine.Object.FindObjectOfType<VRCAvatarDescriptor>();
        if (!avatar) throw new InvalidOperationException("There is no avatar in the scene.");
        var names = Hang(avatar.transform);
        if (!AssetDatabase.IsValidFolder(Folder)) AssetDatabase.CreateFolder("Assets", "Vanessa");
        Animate(avatar, names);
        Tell(avatar, names);
        EditorUtility.SetDirty(avatar);
        AssetDatabase.SaveAssets();
        Debug.Log($"{avatar.name} has {names.Length} rays.");
    }

    static string[] Hang(Transform avatar)
    {
        var old = avatar.Find(Holder);
        if (old) Undo.DestroyObjectImmediate(old.gameObject);
        var holder = new GameObject(Holder).transform;
        Undo.RegisterCreatedObjectUndo(holder.gameObject, "Rays");
        holder.SetParent(avatar, false);
        return Rows.SelectMany(row => row.sides.Select(side =>
        {
            var name = $"Ray_{row.name}_{side}";
            var ray = new GameObject(name).transform;
            ray.SetParent(holder, false);
            ray.position = avatar.position + Vector3.up * row.height;
            ray.localRotation = Quaternion.Euler(0, side, 0);
            Set(ray.gameObject.AddComponent<VRCRaycast>(), name, row.reach);
            return name + Distance;
        })).ToArray();
    }

    // By the names the component is saved under.
    static void Set(VRCRaycast ray, string name, float reach)
    {
        var saved = new SerializedObject(ray);
        Of(saved, "raycastDirection").vector3Value = Vector3.forward;
        Of(saved, "distance").floatValue = reach;
        Of(saved, "applyTransformScale").boolValue = false;
        Choose(Of(saved, "collisionMode"), "HitWorlds");
        // A ray that meets nothing says how far it goes, not what it met last.
        Choose(Of(saved, "behaviorOnMiss"), "SnapToEnd");
        Of(saved, "parameter").stringValue = name;
        saved.ApplyModifiedPropertiesWithoutUndo();
    }

    static SerializedProperty Of(SerializedObject saved, string name) =>
        saved.FindProperty(name) ?? throw new MissingFieldException("VRCRaycast", name);

    static void Choose(SerializedProperty property, string name)
    {
        var index = Array.IndexOf(property.enumNames, name);
        if (index < 0) throw new MissingFieldException(property.name, name);
        property.enumValueIndex = index;
    }

    // The component writes only what the animator has. The author's own files stay as they are.
    internal static void Animate(VRCAvatarDescriptor avatar, string[] names)
    {
        avatar.customizeAnimationLayers = true;
        var layers = avatar.baseAnimationLayers;
        var at = Array.FindIndex(layers, l => l.type == VRCAvatarDescriptor.AnimLayerType.FX);
        if (at < 0) throw new InvalidOperationException("The avatar has no FX layer.");
        var path = $"{Folder}/{avatar.name} FX.controller";
        var controller = Own(layers[at].isDefault ? null : layers[at].animatorController, path,
            () => AnimatorController.CreateAnimatorControllerAtPath(path));
        foreach (var name in names.Where(n => controller.parameters.All(p => p.name != n)))
            controller.AddParameter(name, AnimatorControllerParameterType.Float);
        layers[at].animatorController = controller;
        layers[at].isDefault = false;
        avatar.baseAnimationLayers = layers;
        EditorUtility.SetDirty(controller);
    }

    // And the game tells over OSC what stands in this list. Not synced, they cost nothing.
    internal static void Tell(VRCAvatarDescriptor avatar, string[] names)
    {
        avatar.customExpressions = true;
        var path = $"{Folder}/{avatar.name} Parameters.asset";
        var list = Own(avatar.expressionParameters, path, () =>
        {
            var made = ScriptableObject.CreateInstance<VRCExpressionParameters>();
            AssetDatabase.CreateAsset(made, path);
            return made;
        });
        var known = list.parameters ?? Array.Empty<VRCExpressionParameters.Parameter>();
        list.parameters = known.Where(p => !names.Contains(p.name)).Concat(names.Select(name =>
            new VRCExpressionParameters.Parameter
            {
                name = name,
                valueType = VRCExpressionParameters.ValueType.Float,
                networkSynced = false,
                saved = false,
            })).ToArray();
        avatar.expressionParameters = list;
        EditorUtility.SetDirty(list);
    }

    // A copy to change, once; none to copy: a new one.
    static T Own<T>(UnityEngine.Object theirs, string path, Func<T> make) where T : UnityEngine.Object
    {
        var source = theirs ? AssetDatabase.GetAssetPath(theirs) : "";
        if (source == path) return (T)theirs;
        AssetDatabase.DeleteAsset(path);
        if (source == "") return make();
        AssetDatabase.CopyAsset(source, path);
        return AssetDatabase.LoadAssetAtPath<T>(path);
    }
}
